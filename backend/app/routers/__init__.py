from app.routers.auth import router as auth_router
from app.routers.chat import router as chat_router
from app.routers.files import router as files_router
from app.routers.admin import router as admin_router
from app.routers.voice import router as voice_router
from app.routers.search import router as search_router

__all__ = [
    "auth_router",
    "chat_router",
    "files_router",
    "admin_router",
    "voice_router",
    "search_router"
]
