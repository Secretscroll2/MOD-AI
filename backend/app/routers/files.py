import os
import uuid
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from typing import List
import json
from app.database import get_db
from app.models.auth import User
from app.models.chat import UploadedFile
from app.models.memory import EmbeddingStore
from app.schemas.chat import FileResponse
from app.utils.security import get_current_user
from app.services.files import file_service
from app.services.memory import memory_service
from app.config import settings

router = APIRouter(prefix="/files", tags=["files"])

@router.post("/upload", response_model=FileResponse)
async def upload_file(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # 1. Validation
    file_ext = os.path.splitext(file.filename)[1].lower().replace(".", "")
    if file_ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File extension not allowed. Supported formats: {', '.join(settings.ALLOWED_EXTENSIONS)}"
        )
        
    # Generate unique storage filename
    unique_filename = f"{uuid.uuid4()}_{file.filename}"
    file_path = os.path.join(settings.UPLOAD_DIR, unique_filename)
    
    # Save file contents
    try:
        content = await file.read()
        if len(content) > settings.MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File is too large. Max size is {settings.MAX_FILE_SIZE / (1024*1024)} MB."
            )
            
        with open(file_path, "wb") as f:
            f.write(content)
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not save file payload: {str(e)}"
        )
        
    # Save record to DB
    file_record = UploadedFile(
        user_id=current_user.id,
        filename=unique_filename,
        original_filename=file.filename,
        file_type=file.content_type or "application/octet-stream",
        file_path=file_path,
        size=len(content)
    )
    db.add(file_record)
    db.flush() # Populate file_record.id
    
    # 2. Extract and vector chunk in background (RAG indexing)
    try:
        text_content = file_service.extract_text(file_path, file_record.file_type)
        if text_content and len(text_content.strip()) > 0:
            # Save extracted text cache path if needed
            extracted_path = file_path + ".txt"
            with open(extracted_path, "w", encoding="utf-8") as f:
                f.write(text_content)
            file_record.extracted_text_path = extracted_path
            
            # Create overlapping chunks
            chunks = file_service.chunk_text(text_content, chunk_size=1000, overlap=200)
            
            for idx, chunk in enumerate(chunks):
                # Generate embedding
                vector = await memory_service.get_embedding(chunk)
                
                # Save chunk embedding record
                store_record = EmbeddingStore(
                    file_id=file_record.id,
                    chunk_index=idx,
                    text_content=chunk,
                    embedding_json=json.dumps(vector)
                )
                db.add(store_record)
    except Exception as e:
        # If extraction errors, delete local file and db record
        if os.path.exists(file_path):
            os.remove(file_path)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Failed to process and index document content: {str(e)}"
        )
        
    db.commit()
    db.refresh(file_record)
    
    return file_record

@router.get("", response_model=List[FileResponse])
def list_files(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    files = db.query(UploadedFile).filter(UploadedFile.user_id == current_user.id).order_by(UploadedFile.created_at.desc()).all()
    return files

@router.delete("/{file_id}")
def delete_file(file_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    file_record = db.query(UploadedFile).filter(UploadedFile.id == file_id, UploadedFile.user_id == current_user.id).first()
    if not file_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
        
    # Delete from filesystem
    if os.path.exists(file_record.file_path):
        try:
            os.remove(file_record.file_path)
        except Exception:
            pass
            
    if file_record.extracted_text_path and os.path.exists(file_record.extracted_text_path):
        try:
            os.remove(file_record.extracted_text_path)
        except Exception:
            pass
            
    db.delete(file_record)
    db.commit()
    return {"message": "File deleted successfully"}

@router.get("/{file_id}/extract")
def extract_file_content(file_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    file_record = db.query(UploadedFile).filter(UploadedFile.id == file_id, UploadedFile.user_id == current_user.id).first()
    if not file_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
        
    if file_record.extracted_text_path and os.path.exists(file_record.extracted_text_path):
        with open(file_record.extracted_text_path, "r", encoding="utf-8") as f:
            return {"text": f.read()}
            
    return {"text": "[No text extracted from this file]"}
