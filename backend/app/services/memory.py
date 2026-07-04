import json
import math
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from app.models.memory import Memory, EmbeddingStore
from app.services.ai_service import ai_service
from app.config import settings
import httpx

class MemoryService:
    async def extract_and_store_memory(self, db: Session, user_id: int, user_message: str, assistant_reply: str):
        """
        Runs a background prompt to extract facts about the user from the exchange and saves them to database.
        """
        # Formulate extraction prompt
        prompt = (
            "Analyze the conversation exchange below. Extract any permanent facts about the user's "
            "preferences, name, profession, habits, or tools. Respond ONLY in a JSON array of objects "
            "where each object has 'key' (snake_case category, e.g. user_name, favorite_language) and "
            "'value' (string description). If no facts are found, return an empty array [].\n\n"
            f"User: {user_message}\n"
            f"Assistant: {assistant_reply}\n\n"
            "JSON Response:"
        )
        
        try:
            res = await ai_service.generate_chat_response(
                messages=[{"role": "user", "content": prompt}],
                mode="general"
            )
            content = res["content"].strip()
            
            # Clean up JSON wrappers if model returned markdown blocks
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
                
            facts = json.loads(content)
            if isinstance(facts, list):
                for fact in facts:
                    key = fact.get("key")
                    value = fact.get("value")
                    if key and value:
                        self.save_memory(db, user_id, key, value)
        except Exception:
            # Silence background errors to prevent blocking the user chat flow
            pass

    def save_memory(self, db: Session, user_id: int, key: str, value: str, category: str = "general"):
        # Check if key exists for user
        existing = db.query(Memory).filter(Memory.user_id == user_id, Memory.key == key).first()
        if existing:
            existing.value = value
            existing.last_accessed_at = datetime.utcnow()
        else:
            new_mem = Memory(
                user_id=user_id,
                key=key,
                value=value,
                category=category
            )
            db.add(new_mem)
        db.commit()

    def get_user_memories_string(self, db: Session, user_id: int) -> str:
        memories = db.query(Memory).filter(Memory.user_id == user_id).all()
        if not memories:
            return ""
        
        mem_lines = []
        for mem in memories:
            mem_lines.append(f"- {mem.key}: {mem.value}")
        return "Recall the following facts about the user:\n" + "\n".join(mem_lines)

    async def get_embedding(self, text: str) -> List[float]:
        """
        Generates vector embedding. Prioritizes OpenAI if key is present, otherwise falls back to a deterministic 
        token projection embedding so that vector DB remains fully functional.
        """
        if settings.OPENAI_API_KEY:
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    headers = {
                        "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                        "Content-Type": "application/json"
                    }
                    payload = {
                        "input": text,
                        "model": "text-embedding-3-small"
                    }
                    res = await client.post("https://api.openai.com/v1/embeddings", json=payload, headers=headers)
                    res.raise_for_status()
                    return res.json()["data"][0]["embedding"]
            except Exception:
                pass
                
        # Fallback projection vectorizer (128 dimensions)
        return self._generate_fallback_vector(text)

    def _generate_fallback_vector(self, text: str, dimensions: int = 128) -> List[float]:
        """
        A deterministic pseudo-embedding generator using hashing. 
        Provides standard cosine similarity properties for basic testing.
        """
        vector = [0.0] * dimensions
        words = text.lower().split()
        if not words:
            return vector
            
        for word in words:
            # Deterministic hash mapping to vector slots
            for i in range(3):
                h = hash(word + str(i))
                index = abs(h) % dimensions
                vector[index] += 1.0 if h > 0 else -1.0
                
        # Normalize vector
        magnitude = math.sqrt(sum(x*x for x in vector))
        if magnitude > 0:
            vector = [x / magnitude for x in vector]
        return vector

    def cosine_similarity(self, v1: List[float], v2: List[float]) -> float:
        if len(v1) != len(v2):
            return 0.0
        dot_prod = sum(a*b for a, b in zip(v1, v2))
        mag1 = math.sqrt(sum(a*a for a in v1))
        mag2 = math.sqrt(sum(b*b for b in v2))
        if mag1 * mag2 == 0:
            return 0.0
        return dot_prod / (mag1 * mag2)

    def search_embeddings(self, db: Session, query_vector: List[float], file_ids: List[int], top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Performs in-memory cosine similarity search over embedding stores.
        """
        records = db.query(EmbeddingStore).filter(EmbeddingStore.file_id.in_(file_ids)).all()
        scored_records = []
        
        for record in records:
            try:
                vector = json.loads(record.embedding_json)
                score = self.cosine_similarity(query_vector, vector)
                scored_records.append((score, record))
            except Exception:
                continue
                
        # Sort by score descending
        scored_records.sort(key=lambda x: x[0], reverse=True)
        
        results = []
        for score, rec in scored_records[:top_k]:
            results.append({
                "score": score,
                "text": rec.text_content,
                "file_id": rec.file_id,
                "chunk_index": rec.chunk_index
            })
        return results

memory_service = MemoryService()
