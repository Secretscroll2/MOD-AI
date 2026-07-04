from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
import datetime
from app.database import Base

class Memory(Base):
    __tablename__ = "memories"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    key = Column(String, nullable=False, index=True) # e.g. "user_name", "coding_language_preference"
    value = Column(Text, nullable=False) # e.g. "Daniel", "Python and JavaScript"
    category = Column(String, default="general") # 'personal', 'preference', 'project', 'general'
    decay_score = Column(Float, default=1.0) # Used to prioritize retrieval, decays over time
    last_accessed_at = Column(DateTime, default=datetime.datetime.utcnow)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
    user = relationship("User", back_populates="memories")

class EmbeddingStore(Base):
    __tablename__ = "embedding_stores"
    
    id = Column(Integer, primary_key=True, index=True)
    file_id = Column(Integer, ForeignKey("uploaded_files.id", ondelete="CASCADE"), nullable=True)
    chunk_index = Column(Integer, nullable=True)
    text_content = Column(Text, nullable=False)
    embedding_json = Column(Text, nullable=False) # Serialized float list of the vector embedding
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
    file = relationship("UploadedFile")
