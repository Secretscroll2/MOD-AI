import os
import uuid
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.auth import User
from app.utils.security import get_current_user
from app.services.voice import voice_service
from app.config import settings

router = APIRouter(prefix="/voice", tags=["voice"])

@router.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    # Verify file extension
    file_ext = os.path.splitext(file.filename)[1].lower().replace(".", "")
    if file_ext not in ["mp3", "wav", "webm", "m4a", "ogg"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported audio format. Use mp3, wav, webm, m4a, or ogg."
        )
        
    unique_filename = f"{uuid.uuid4()}_{file.filename}"
    file_path = os.path.join(settings.UPLOAD_DIR, "voice", unique_filename)
    
    try:
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not save audio payload: {str(e)}"
        )
        
    # Call STT
    transcription = await voice_service.speech_to_text(file_path)
    
    # Clean up file
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
        except Exception:
            pass
            
    return {"text": transcription}

@router.get("/synthesize")
async def synthesize_speech(
    text: str,
    current_user: User = Depends(get_current_user)
):
    if not text.strip():
        raise HTTPException(status_code=400, detail="Text parameter cannot be empty.")
        
    unique_filename = f"tts_{uuid.uuid4()}.mp3"
    file_path = os.path.join(settings.UPLOAD_DIR, "voice", unique_filename)
    
    # Run voice synthesis
    audio_path = await voice_service.text_to_speech(text, file_path)
    
    if audio_path and os.path.exists(audio_path):
        # Return path so client can play. Note: standard production returns file stream.
        # We can serve it statically or return FileResponse.
        return FileResponse(
            path=audio_path,
            media_type="audio/mpeg",
            filename=unique_filename
        )
        
    # Return indicator that server-side TTS is not configured.
    # Frontend will automatically fallback to client-side speech synthesis.
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Server-side TTS not configured or unavailable. Use client-side Web Speech synthesis instead."
    )
