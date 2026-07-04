import os
import httpx
from app.config import settings

class VoiceService:
    async def speech_to_text(self, file_path: str) -> str:
        """
        Transcribes audio to text. Uses OpenAI Whisper if key is present, otherwise falls back to static template.
        """
        if settings.OPENAI_API_KEY:
            try:
                headers = {"Authorization": f"Bearer {settings.OPENAI_API_KEY}"}
                async with httpx.AsyncClient(timeout=30.0) as client:
                    with open(file_path, "rb") as f:
                        files = {"file": (os.path.basename(file_path), f, "audio/mpeg")}
                        data = {"model": "whisper-1"}
                        res = await client.post(
                            "https://api.openai.com/v1/audio/transcriptions",
                            headers=headers,
                            files=files,
                            data=data
                        )
                        res.raise_for_status()
                        return res.json().get("text", "")
            except Exception as e:
                return f"[Whisper API error: {str(e)}. Fallback to voice transcription mock: Please analyze the audio file.]"
                
        return "Hello! I am speaking to you via voice input. Let's start the chat."

    async def text_to_speech(self, text: str, output_path: str) -> Optional[str]:
        """
        Synthesizes text to speech. Uses OpenAI TTS if key is present, otherwise returns None (frontend will fallback 
        to browser SpeechSynthesis).
        """
        if settings.OPENAI_API_KEY:
            try:
                headers = {
                    "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": "tts-1",
                    "input": text,
                    "voice": "alloy"
                }
                async with httpx.AsyncClient(timeout=30.0) as client:
                    res = await client.post(
                        "https://api.openai.com/v1/audio/speech",
                        headers=headers,
                        json=payload
                    )
                    res.raise_for_status()
                    
                    with open(output_path, "wb") as f:
                        f.write(res.content)
                    return output_path
            except Exception:
                pass
                
        return None

voice_service = VoiceService()
