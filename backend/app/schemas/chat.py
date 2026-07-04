from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class MessageBase(BaseModel):
    role: str # 'user', 'assistant', 'system'
    content: str
    thinking_content: Optional[str] = None
    voice_url: Optional[str] = None

class MessageCreate(BaseModel):
    content: str
    mode: Optional[str] = "general" # 'general', 'reasoning', 'coding', 'study', 'creative', 'research'
    voice_output: Optional[bool] = False

class MessageResponse(MessageBase):
    id: int
    chat_id: int
    created_at: datetime

    class Config:
        from_attributes = True

class ChatBase(BaseModel):
    name: str
    mode: str

class ChatCreate(BaseModel):
    name: Optional[str] = "New Conversation"
    mode: Optional[str] = "general"
    file_ids: Optional[List[int]] = None

class ChatUpdate(BaseModel):
    name: Optional[str] = None
    mode: Optional[str] = None

class FileResponse(BaseModel):
    id: int
    original_filename: str
    file_type: str
    size: int
    created_at: datetime

    class Config:
        from_attributes = True

class ChatResponse(ChatBase):
    id: int
    user_id: int
    summary: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    files: List[FileResponse] = []

    class Config:
        from_attributes = True
