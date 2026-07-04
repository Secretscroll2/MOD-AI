from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime

class PreferenceBase(BaseModel):
    theme: str
    default_model: str
    language: str
    voice_output_enabled: bool
    system_prompt_custom: Optional[str] = None

class PreferenceUpdate(BaseModel):
    theme: Optional[str] = None
    default_model: Optional[str] = None
    language: Optional[str] = None
    voice_output_enabled: Optional[bool] = None
    system_prompt_custom: Optional[str] = None

class PreferenceResponse(PreferenceBase):
    id: int
    user_id: int
    updated_at: datetime

    class Config:
        from_attributes = True

class MetricResponse(BaseModel):
    id: int
    user_id: Optional[int]
    endpoint: str
    model_used: Optional[str]
    prompt_tokens: int
    completion_tokens: int
    duration_seconds: float
    created_at: datetime

    class Config:
        from_attributes = True

class SystemSettingResponse(BaseModel):
    key: str
    value: str
    category: str

    class Config:
        from_attributes = True

class SystemSettingUpdate(BaseModel):
    value: str

class ServerHealth(BaseModel):
    status: str
    cpu_usage_percent: float
    memory_usage_percent: float
    disk_free_gb: float
    active_connections: int
    uptime_seconds: float
