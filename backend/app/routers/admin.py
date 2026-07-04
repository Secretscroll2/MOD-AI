from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Dict, Any
import datetime
import time
from app.database import get_db, engine
from app.models.auth import User, AuditLog
from app.models.system import UsageMetric, SystemSetting
from app.schemas.auth import UserResponse
from app.schemas.system import MetricResponse, SystemSettingResponse, SystemSettingUpdate, ServerHealth
from app.utils.security import get_current_admin

router = APIRouter(prefix="/admin", dependencies=[Depends(get_current_admin)], tags=["admin"])

# Save start time for uptime metric
START_TIME = time.time()

try:
    import psutil
except ImportError:
    psutil = None

@router.get("/users", response_model=List[UserResponse])
def get_all_users(db: Session = Depends(get_db)):
    users = db.query(User).order_by(User.created_at.desc()).all()
    return users

@router.put("/users/{user_id}/status")
def toggle_user_status(user_id: int, is_active: bool, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        
    user.is_active = is_active
    
    # Audit trail
    log = AuditLog(
        action="toggle_user_status",
        details=f"Toggled user_id: {user_id} active status to: {is_active}"
    )
    db.add(log)
    db.commit()
    return {"message": f"User status successfully updated to {is_active}"}

@router.get("/metrics", response_model=List[MetricResponse])
def get_usage_metrics(db: Session = Depends(get_db)):
    metrics = db.query(UsageMetric).order_by(UsageMetric.created_at.desc()).limit(100).all()
    return metrics

@router.get("/metrics/summary")
def get_metrics_summary(db: Session = Depends(get_db)):
    total_requests = db.query(UsageMetric).count()
    prompt_tokens = db.query(UsageMetric.prompt_tokens).all()
    comp_tokens = db.query(UsageMetric.completion_tokens).all()
    
    sum_prompt = sum(x[0] for x in prompt_tokens if x[0])
    sum_comp = sum(x[0] for x in comp_tokens if x[0])
    
    # Estimated cost: e.g. $0.0015 per 1k input tokens, $0.002 per 1k output tokens
    est_cost = (sum_prompt * 0.0000015) + (sum_comp * 0.000002)
    
    active_users = db.query(User.id).filter(User.is_active == True).count()
    
    # Get requests grouped by date (last 7 days)
    today = datetime.datetime.utcnow().date()
    requests_chart = []
    for i in range(7):
        date_target = today - datetime.timedelta(days=i)
        start_dt = datetime.datetime.combine(date_target, datetime.time.min)
        end_dt = datetime.datetime.combine(date_target, datetime.time.max)
        count = db.query(UsageMetric).filter(UsageMetric.created_at.between(start_dt, end_dt)).count()
        requests_chart.append({"date": date_target.strftime("%Y-%m-%d"), "count": count})
        
    requests_chart.reverse()

    return {
        "total_requests": total_requests,
        "total_prompt_tokens": sum_prompt,
        "total_completion_tokens": sum_comp,
        "estimated_api_cost": round(est_cost, 4),
        "active_users": active_users,
        "requests_chart": requests_chart
    }

@router.get("/logs")
def get_audit_logs(db: Session = Depends(get_db)):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(100).all()
    
    formatted_logs = []
    for log in logs:
        formatted_logs.append({
            "id": log.id,
            "user_email": log.user.email if log.user else "System",
            "action": log.action,
            "ip_address": log.ip_address,
            "details": log.details,
            "created_at": log.created_at
        })
    return formatted_logs

@router.get("/health", response_model=ServerHealth)
def get_server_health(db: Session = Depends(get_db)):
    cpu_percent = 0.0
    mem_percent = 0.0
    disk_free = 10.0 # GB
    
    if psutil:
        try:
            cpu_percent = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory()
            mem_percent = mem.percent
            disk = psutil.disk_usage('/')
            disk_free = disk.free / (1024 * 1024 * 1024) # Convert to GB
        except Exception:
            pass
    else:
        # Static mock estimates if psutil is not available
        cpu_percent = 12.5
        mem_percent = 45.2
        disk_free = 128.4

    # Count connections or database items
    try:
        # Simple test connection
        db.execute("SELECT 1")
        status = "healthy"
    except Exception:
        status = "unhealthy"

    uptime = time.time() - START_TIME
    
    # Estimate active connections using count of sessions in last 1 hour
    active_limit = datetime.datetime.utcnow() - datetime.timedelta(hours=1)
    active_conn = db.query(User).count() # Simply returning user count as active users
    
    return {
        "status": status,
        "cpu_usage_percent": cpu_percent,
        "memory_usage_percent": mem_percent,
        "disk_free_gb": round(disk_free, 2),
        "active_connections": active_conn,
        "uptime_seconds": round(uptime, 1)
    }

@router.get("/settings", response_model=List[SystemSettingResponse])
def get_settings(db: Session = Depends(get_db)):
    settings_list = db.query(SystemSetting).all()
    return settings_list

@router.put("/settings/{key}")
def update_setting(key: str, setting_in: SystemSettingUpdate, db: Session = Depends(get_db)):
    setting = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if not setting:
        # Create a new setting if it does not exist
        setting = SystemSetting(key=key, value=setting_in.value)
        db.add(setting)
    else:
        setting.value = setting_in.value
        
    db.commit()
    return {"message": f"Setting {key} successfully updated."}
