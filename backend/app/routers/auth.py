from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.auth import User, UserSession, AuditLog
from app.models.system import UserPreference
from app.schemas.auth import UserCreate, UserResponse, UserLogin, Token, PasswordReset
from app.services.auth import get_password_hash, verify_password, create_access_token, create_refresh_token
from app.utils.security import get_current_user
import datetime

router = APIRouter(prefix="/auth", tags=["authentication"])

@router.post("/register", response_model=UserResponse)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    # Check if user already exists
    existing = db.query(User).filter(User.email == user_in.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The user with this email already exists in the system."
        )
        
    # Check if this is the first user registered - bootstrap as admin
    is_first = db.query(User).count() == 0
    role = "admin" if is_first else "user"
    
    hashed_pwd = get_password_hash(user_in.password)
    user = User(
        email=user_in.email,
        hashed_password=hashed_pwd,
        role=role,
        is_active=True,
        is_verified=True # Auto-verify for quick initial run
    )
    db.add(user)
    db.flush() # Populate user.id
    
    # Create default preferences
    prefs = UserPreference(
        user_id=user.id,
        theme="dark",
        default_model="llama-3"
    )
    db.add(prefs)
    
    # Audit log
    log = AuditLog(
        user_id=user.id,
        action="register",
        details=f"User registered with role: {role}"
    )
    db.add(log)
    
    db.commit()
    db.refresh(user)
    return user

@router.post("/login", response_model=Token)
def login(user_in: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == user_in.email).first()
    if not user or not verify_password(user_in.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect email or password"
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user account"
        )
        
    # Generate tokens
    access_token = create_access_token(subject=user.email, role=user.role)
    refresh_token = create_refresh_token(subject=user.email)
    
    # Save session
    session = UserSession(
        user_id=user.id,
        refresh_token=refresh_token,
        expires_at=datetime.datetime.utcnow() + datetime.timedelta(days=30)
    )
    db.add(session)
    
    # Log audit trail
    log = AuditLog(
        user_id=user.id,
        action="login",
        details="User logged in successfully"
    )
    db.add(log)
    
    db.commit()
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "role": user.role
    }

@router.post("/refresh", response_model=Token)
def refresh_token(refresh_token: str, db: Session = Depends(get_db)):
    # Validate session
    session = db.query(UserSession).filter(UserSession.refresh_token == refresh_token).first()
    if not session or session.expires_at < datetime.datetime.utcnow():
        if session:
            db.delete(session)
            db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token"
        )
        
    user = db.query(User).filter(User.id == session.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive"
        )
        
    # Rotate tokens
    access_token = create_access_token(subject=user.email, role=user.role)
    new_refresh = create_refresh_token(subject=user.email)
    
    # Update session
    session.refresh_token = new_refresh
    session.expires_at = datetime.datetime.utcnow() + datetime.timedelta(days=30)
    db.commit()
    
    return {
        "access_token": access_token,
        "refresh_token": new_refresh,
        "token_type": "bearer",
        "role": user.role
    }

@router.post("/logout")
def logout(refresh_token: str, db: Session = Depends(get_db)):
    session = db.query(UserSession).filter(UserSession.refresh_token == refresh_token).first()
    if session:
        # Audit log
        log = AuditLog(
            user_id=session.user_id,
            action="logout",
            details="User logged out"
        )
        db.add(log)
        db.delete(session)
        db.commit()
    return {"message": "Logged out successfully"}

@router.post("/reset-password")
def reset_password(reset_in: PasswordReset, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == reset_in.email).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
        
    user.hashed_password = get_password_hash(reset_in.new_password)
    
    # Audit log
    log = AuditLog(
        user_id=user.id,
        action="reset_password",
        details="Password reset requested and updated"
    )
    db.add(log)
    db.commit()
    
    return {"message": "Password updated successfully"}

@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user
