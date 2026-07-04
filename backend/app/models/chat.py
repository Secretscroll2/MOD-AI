from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
import datetime
from app.database import Base

class Chat(Base):
    __tablename__ = "chats"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name = Column(String, nullable=False, default="New Conversation")
    summary = Column(String, nullable=True)
    mode = Column(String, default="general") # 'general', 'reasoning', 'coding', 'study', 'creative', 'research'
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
    
    user = relationship("User", back_populates="chats")
    messages = relationship("Message", back_populates="chat", cascade="all, delete-orphan")
    files = relationship("ChatFileAssociation", back_populates="chat", cascade="all, delete-orphan")

class Message(Base):
    __tablename__ = "messages"
    
    id = Column(Integer, primary_key=True, index=True)
    chat_id = Column(Integer, ForeignKey("chats.id", ondelete="CASCADE"), nullable=False)
    role = Column(String, nullable=False) # 'user', 'assistant', 'system'
    content = Column(Text, nullable=False)
    thinking_content = Column(Text, nullable=True) # DeepSeek-R1 <think> block contents
    voice_url = Column(String, nullable=True) # Generated voice output file path
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
    chat = relationship("Chat", back_populates="messages")

class UploadedFile(Base):
    __tablename__ = "uploaded_files"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    filename = Column(String, nullable=False) # UUID or hash name
    original_filename = Column(String, nullable=False) # e.g. "resume.pdf"
    file_type = Column(String, nullable=False) # e.g. "application/pdf"
    file_path = Column(String, nullable=False)
    extracted_text_path = Column(String, nullable=True)
    size = Column(Integer, nullable=False) # in bytes
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
    uploader = relationship("User", back_populates="files")
    chats = relationship("ChatFileAssociation", back_populates="file", cascade="all, delete-orphan")

class ChatFileAssociation(Base):
    __tablename__ = "chat_file_associations"
    
    chat_id = Column(Integer, ForeignKey("chats.id", ondelete="CASCADE"), primary_key=True)
    file_id = Column(Integer, ForeignKey("uploaded_files.id", ondelete="CASCADE"), primary_key=True)
    
    chat = relationship("Chat", back_populates="files")
    file = relationship("UploadedFile", back_populates="chats")
