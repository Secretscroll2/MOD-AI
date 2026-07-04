from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
import os
from app.config import settings
from app.database import engine, Base
from app.routers import auth_router, chat_router, files_router, admin_router, voice_router, search_router

# Bootstrap Database Tables automatically if they don't exist yet
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="MOD AI: A production-ready modular AI platform supporting multi-mode chat, memory, and OCR file processing.",
    version="1.0.0"
)

# Set up CORS middleware for dev client access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, configure exact client origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount directory to serve speech synthesizer outputs statically
voice_dir = os.path.join(settings.UPLOAD_DIR, "voice")
os.makedirs(voice_dir, exist_ok=True)
app.mount("/static/voice", StaticFiles(directory=voice_dir), name="voice")

# Standard Exception Handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": f"An internal server error occurred: {str(exc)}"}
    )

# Include Routers with version prefix
app.include_router(auth_router, prefix=settings.API_V1_STR)
app.include_router(chat_router, prefix=settings.API_V1_STR)
app.include_router(files_router, prefix=settings.API_V1_STR)
app.include_router(admin_router, prefix=settings.API_V1_STR)
app.include_router(voice_router, prefix=settings.API_V1_STR)
app.include_router(search_router, prefix=settings.API_V1_STR)

@app.get("/")
def read_root():
    return {
        "status": "online",
        "message": f"Welcome to the {settings.PROJECT_NAME} API. Access documentation at /docs."
    }
