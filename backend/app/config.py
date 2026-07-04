import os
from pydantic_settings import BaseSettings
from typing import Set

class Settings(BaseSettings):
    PROJECT_NAME: str = "MOD AI Platform"
    API_V1_STR: str = "/api/v1"
    
    # Security & JWT
    SECRET_KEY: str = os.getenv("SECRET_KEY", "super-secret-mod-ai-encryption-key-for-jwt-tokens-2026")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours
    
    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./mod_ai.db")
    
    # Redis
    REDIS_URL: str = os.getenv("REDIS_URL", "") # Empty means fallback to memory cache
    
    # Uploads
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "./uploads")
    MAX_FILE_SIZE: int = 20 * 1024 * 1024  # 20 MB
    ALLOWED_EXTENSIONS: Set[str] = {"pdf", "docx", "txt", "csv", "xlsx", "xls", "pptx", "png", "jpg", "jpeg", "zip", "md"}
    
    # AI Keys
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "")
    QWEN_API_KEY: str = os.getenv("QWEN_API_KEY", "") # Or DashScope
    MISTRAL_API_KEY: str = os.getenv("MISTRAL_API_KEY", "")
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    
    # Ollama endpoint for local models
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    
    # Web Search
    SERPER_API_KEY: str = os.getenv("SERPER_API_KEY", "") # Fallback to DuckDuckGo search if empty

    class Config:
        case_sensitive = True
        env_file = ".env"

settings = Settings()

# Ensure directories exist
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
os.makedirs(os.path.join(settings.UPLOAD_DIR, "extracted"), exist_ok=True)
os.makedirs(os.path.join(settings.UPLOAD_DIR, "voice"), exist_ok=True)
