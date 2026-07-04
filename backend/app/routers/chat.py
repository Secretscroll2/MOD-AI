from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from typing import List, Optional
import json
import datetime
from app.database import get_db
from app.models.auth import User
from app.models.chat import Chat, Message, UploadedFile, ChatFileAssociation
from app.models.system import UsageMetric
from app.schemas.chat import ChatCreate, ChatResponse, ChatUpdate, MessageResponse, MessageCreate
from app.utils.security import get_current_user
from app.services.ai_service import ai_service
from app.services.memory import memory_service

router = APIRouter(prefix="/chats", tags=["chat"])

@router.get("", response_model=List[ChatResponse])
def get_chats(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    chats = db.query(Chat).filter(Chat.user_id == current_user.id).order_by(Chat.updated_at.desc()).all()
    
    # Map to schema manually to load files association due to lazy load
    res = []
    for chat in chats:
        files = [
            {"id": assoc.file.id, "original_filename": assoc.file.original_filename, "file_type": assoc.file.file_type, "size": assoc.file.size, "created_at": assoc.file.created_at}
            for assoc in chat.files
        ]
        res.append({
            "id": chat.id,
            "user_id": chat.user_id,
            "name": chat.name,
            "mode": chat.mode,
            "summary": chat.summary,
            "created_at": chat.created_at,
            "updated_at": chat.updated_at,
            "files": files
        })
    return res

@router.post("", response_model=ChatResponse)
def create_chat(chat_in: ChatCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    chat = Chat(
        user_id=current_user.id,
        name=chat_in.name or "New Conversation",
        mode=chat_in.mode or "general"
    )
    db.add(chat)
    db.flush()
    
    # Associate files if any
    if chat_in.file_ids:
        for file_id in chat_in.file_ids:
            file_record = db.query(UploadedFile).filter(UploadedFile.id == file_id, UploadedFile.user_id == current_user.id).first()
            if file_record:
                assoc = ChatFileAssociation(chat_id=chat.id, file_id=file_id)
                db.add(assoc)
                
    db.commit()
    db.refresh(chat)
    
    # Return formatted chat response
    files_list = [
        {"id": assoc.file.id, "original_filename": assoc.file.original_filename, "file_type": assoc.file.file_type, "size": assoc.file.size, "created_at": assoc.file.created_at}
        for assoc in chat.files
    ]
    return {
        "id": chat.id,
        "user_id": chat.user_id,
        "name": chat.name,
        "mode": chat.mode,
        "summary": chat.summary,
        "created_at": chat.created_at,
        "updated_at": chat.updated_at,
        "files": files_list
    }

@router.get("/{chat_id}", response_model=ChatResponse)
def get_chat(chat_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == current_user.id).first()
    if not chat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found")
        
    files_list = [
        {"id": assoc.file.id, "original_filename": assoc.file.original_filename, "file_type": assoc.file.file_type, "size": assoc.file.size, "created_at": assoc.file.created_at}
        for assoc in chat.files
    ]
    return {
        "id": chat.id,
        "user_id": chat.user_id,
        "name": chat.name,
        "mode": chat.mode,
        "summary": chat.summary,
        "created_at": chat.created_at,
        "updated_at": chat.updated_at,
        "files": files_list
    }

@router.put("/{chat_id}", response_model=ChatResponse)
def update_chat(chat_id: int, chat_in: ChatUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == current_user.id).first()
    if not chat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found")
        
    if chat_in.name is not None:
        chat.name = chat_in.name
    if chat_in.mode is not None:
        chat.mode = chat_in.mode
        
    db.commit()
    db.refresh(chat)
    
    files_list = [
        {"id": assoc.file.id, "original_filename": assoc.file.original_filename, "file_type": assoc.file.file_type, "size": assoc.file.size, "created_at": assoc.file.created_at}
        for assoc in chat.files
    ]
    return {
        "id": chat.id,
        "user_id": chat.user_id,
        "name": chat.name,
        "mode": chat.mode,
        "summary": chat.summary,
        "created_at": chat.created_at,
        "updated_at": chat.updated_at,
        "files": files_list
    }

@router.delete("/{chat_id}")
def delete_chat(chat_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == current_user.id).first()
    if not chat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found")
        
    db.delete(chat)
    db.commit()
    return {"message": "Chat deleted successfully"}

@router.get("/{chat_id}/messages", response_model=List[MessageResponse])
def get_chat_messages(chat_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == current_user.id).first()
    if not chat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found")
        
    messages = db.query(Message).filter(Message.chat_id == chat_id).order_by(Message.created_at.asc()).all()
    return messages

@router.post("/{chat_id}/send")
async def send_message(
    chat_id: int,
    msg_in: MessageCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    chat = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == current_user.id).first()
    if not chat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found")
        
    # 1. Retrieve history (last 10 messages for window)
    history_records = db.query(Message).filter(Message.chat_id == chat_id).order_by(Message.created_at.desc()).limit(10).all()
    history_records.reverse()
    
    messages_payload = []
    for m in history_records:
        messages_payload.append({"role": m.role, "content": m.content})
        
    # Append current user query
    messages_payload.append({"role": "user", "content": msg_in.content})
    
    # 2. Extract facts/memory for user
    memories_context = memory_service.get_user_memories_string(db, current_user.id)
    
    # 3. Handle document search (RAG) if files associated
    rag_context = ""
    assoc_files = [assoc.file_id for assoc in chat.files]
    if assoc_files:
        query_vec = await memory_service.get_embedding(msg_in.content)
        similar_chunks = memory_service.search_embeddings(db, query_vec, assoc_files, top_k=4)
        if similar_chunks:
            chunks_text = []
            for item in similar_chunks:
                chunks_text.append(f"[Relevant file chunk]: {item['text']}")
            rag_context = "Refer to the following segments extracted from uploaded documents to answer:\n" + "\n".join(chunks_text)
            
    # Combine system prompts
    system_custom = current_user.preferences.system_prompt_custom if current_user.preferences else None
    assembled_custom = ""
    if memories_context:
        assembled_custom += f"{memories_context}\n\n"
    if rag_context:
        assembled_custom += f"{rag_context}\n\n"
    if system_custom:
        assembled_custom += f"User specified instruction overrides:\n{system_custom}"
        
    # Write User message record to DB
    user_msg = Message(
        chat_id=chat_id,
        role="user",
        content=msg_in.content
    )
    db.add(user_msg)
    chat.updated_at = datetime.datetime.utcnow()
    db.commit()
    
    # Determine model from user preferences or fallback
    model_name = current_user.preferences.default_model if current_user.preferences else "llama-3"
    
    # Response stream callback helper
    async def stream_generator():
        full_content = ""
        full_thinking = ""
        in_thinking = False
        
        async for chunk in ai_service.generate_chat_stream(
            messages=messages_payload,
            mode=chat.mode,
            model=model_name,
            custom_prompt=assembled_custom if assembled_custom else None
        ):
            # Check for thinking indicator
            if chunk.startswith("__THINK_CHUNK__:"):
                token = chunk.replace("__THINK_CHUNK__:", "")
                if token == "<thinking>\n":
                    in_thinking = True
                    continue
                if token == "\n</thinking>\n\n":
                    in_thinking = False
                    continue
                full_thinking += token
                yield f"data: {json.dumps({'type': 'think', 'chunk': token})}\n\n"
            else:
                full_content += chunk
                yield f"data: {json.dumps({'type': 'content', 'chunk': chunk})}\n\n"
                
        # Save assistant message to DB once stream completes
        db_new = SessionLocal() # Separate session since stream is async running detached
        try:
            assistant_msg = Message(
                chat_id=chat_id,
                role="assistant",
                content=full_content,
                thinking_content=full_thinking if full_thinking else None
            )
            db_new.add(assistant_msg)
            
            # Save token stats mockup
            prompt_tokens = len(msg_in.content.split()) * 2
            comp_tokens = len(full_content.split()) * 2
            metric = UsageMetric(
                user_id=current_user.id,
                endpoint=f"/chats/{chat_id}/send",
                model_used=model_name,
                prompt_tokens=prompt_tokens,
                completion_tokens=comp_tokens,
                duration_seconds=3.0
            )
            db_new.add(metric)
            
            # Update Chat name if it was default
            chat_record = db_new.query(Chat).filter(Chat.id == chat_id).first()
            if chat_record and chat_record.name == "New Conversation":
                # Formulate short 3-word title based on user content
                title = " ".join(msg_in.content.split()[:4])
                if len(title) > 30:
                    title = title[:30] + "..."
                chat_record.name = title or "Active Chat"
                
            db_new.commit()
            
            # Run background facts memory extractor
            background_tasks.add_task(
                memory_service.extract_and_store_memory,
                db_new,
                current_user.id,
                msg_in.content,
                full_content
            )
        except Exception:
            pass
        finally:
            db_new.close()
            
    # SessionLocal import definition for stream context
    from app.database import SessionLocal

    return StreamingResponse(stream_generator(), media_type="text/event-stream")
