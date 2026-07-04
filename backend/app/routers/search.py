from fastapi import APIRouter, Depends, HTTPException, status
from typing import List, Dict, Any
from app.utils.security import get_current_user
from app.models.auth import User
from app.services.search import search_service

router = APIRouter(prefix="/search", tags=["search"])

@router.get("")
async def search_web(
    q: str,
    current_user: User = Depends(get_current_user)
):
    if not q.strip():
        raise HTTPException(status_code=400, detail="Query parameter 'q' cannot be empty.")
        
    results = await search_service.perform_search(q)
    return {"results": results}

@router.get("/scrape")
async def scrape_webpage(
    url: str,
    current_user: User = Depends(get_current_user)
):
    if not url.strip():
        raise HTTPException(status_code=400, detail="URL parameter cannot be empty.")
        
    content = await search_service.scrape_url(url)
    return {"content": content}
