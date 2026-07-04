import json
import httpx
import asyncio
from typing import AsyncGenerator, Dict, Any, List, Optional
from app.config import settings

class AIService:
    def __init__(self):
        self.openai_key = settings.OPENAI_API_KEY
        self.deepseek_key = settings.DEEPSEEK_API_KEY
        self.qwen_key = settings.QWEN_API_KEY
        self.mistral_key = settings.MISTRAL_API_KEY
        self.ollama_url = settings.OLLAMA_BASE_URL
        
    def _get_system_prompt(self, mode: str, custom_prompt: Optional[str] = None) -> str:
        if custom_prompt:
            return custom_prompt
            
        base_prompt = "You are MOD AI, a production-grade, state-of-the-art AI assistant."
        
        if mode == "coding":
            return base_prompt + (
                " You are in Coding Mode. Provide clean, secure, and production-ready code. "
                "Adhere to SOLID principles, use proper naming conventions, write docstrings/comments, "
                "and explain key architectural designs. Highlight bugs and suggest optimization strategies."
            )
        elif mode == "reasoning":
            return base_prompt + (
                " You are in Reasoning Mode. You MUST first think step-by-step before answering. "
                "Place your internal reasoning process inside a `<think>` block, followed by your final answer. "
                "Example format: <think>step 1... step 2...</think> Final Answer..."
            )
        elif mode == "study":
            return base_prompt + (
                " You are in Study Mode. Act as an expert academic tutor. Help the user understand "
                "concepts by breaking them down, using mathematical LaTeX notation where appropriate, "
                "asking clarifying questions, and encouraging active learning rather than just giving answers."
            )
        elif mode == "creative":
            return base_prompt + (
                " You are in Creative Writing Mode. Focus on narrative, storytelling, brainstorming, "
                "vivid vocabulary, metaphors, and highly engaging output tailored to the user's creative prompt."
            )
        elif mode == "research":
            return base_prompt + (
                " You are in Research Mode. Formulate structured, objective, and deeply comprehensive "
                "responses. Incorporate facts, organize findings with clear headings/bullet points, and "
                "always list citations and references for source material provided."
            )
        else:
            return base_prompt + " Answer the user's questions clearly, accurately, and helpful."

    async def generate_chat_response(
        self,
        messages: List[Dict[str, str]],
        mode: str = "general",
        model: Optional[str] = None,
        custom_prompt: Optional[str] = None,
        images_base64: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Non-streaming response generator. Returns final text and thinking content.
        """
        system_prompt = self._get_system_prompt(mode, custom_prompt)
        payload_messages = [{"role": "system", "content": system_prompt}]
        
        # Add conversation messages
        for msg in messages:
            payload_messages.append({"role": msg["role"], "content": msg["content"]})
            
        # Append images if vision mode
        if images_base64 and len(payload_messages) > 0:
            last_user_idx = next((i for i in reversed(range(len(payload_messages))) if payload_messages[i]["role"] == "user"), None)
            if last_user_idx is not None:
                content_list = [{"type": "text", "text": payload_messages[last_user_idx]["content"]}]
                for img in images_base64:
                    content_list.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{img}"}
                    })
                payload_messages[last_user_idx]["content"] = content_list

        # Determine target provider
        provider, model_name = self._resolve_provider_and_model(model, mode)
        
        try:
            if provider == "openai" and self.openai_key:
                return await self._call_openai(payload_messages, model_name)
            elif provider == "deepseek" and self.deepseek_key:
                return await self._call_deepseek(payload_messages, model_name)
            elif provider == "ollama":
                return await self._call_ollama(payload_messages, model_name)
            else:
                # Default fallback mockup generator
                return await self._generate_mock_response(payload_messages, mode)
        except Exception as e:
            # Fallback mockup in case of API failure
            return await self._generate_mock_response(payload_messages, mode, error_log=str(e))

    async def generate_chat_stream(
        self,
        messages: List[Dict[str, str]],
        mode: str = "general",
        model: Optional[str] = None,
        custom_prompt: Optional[str] = None,
        images_base64: Optional[List[str]] = None
    ) -> AsyncGenerator[str, None]:
        """
        Streaming response generator yielding server-sent event string chunks.
        """
        system_prompt = self._get_system_prompt(mode, custom_prompt)
        payload_messages = [{"role": "system", "content": system_prompt}]
        
        for msg in messages:
            payload_messages.append({"role": msg["role"], "content": msg["content"]})
            
        if images_base64 and len(payload_messages) > 0:
            last_user_idx = next((i for i in reversed(range(len(payload_messages))) if payload_messages[i]["role"] == "user"), None)
            if last_user_idx is not None:
                content_list = [{"type": "text", "text": payload_messages[last_user_idx]["content"]}]
                for img in images_base64:
                    content_list.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{img}"}
                    })
                payload_messages[last_user_idx]["content"] = content_list

        provider, model_name = self._resolve_provider_and_model(model, mode)
        
        try:
            if provider == "openai" and self.openai_key:
                async for chunk in self._stream_openai(payload_messages, model_name):
                    yield chunk
            elif provider == "deepseek" and self.deepseek_key:
                async for chunk in self._stream_deepseek(payload_messages, model_name):
                    yield chunk
            elif provider == "ollama":
                async for chunk in self._stream_ollama(payload_messages, model_name):
                    yield chunk
            else:
                async for chunk in self._stream_mock_response(payload_messages, mode):
                    yield chunk
        except Exception as e:
            async for chunk in self._stream_mock_response(payload_messages, mode, error_log=str(e)):
                yield chunk

    def _resolve_provider_and_model(self, model: Optional[str], mode: str) -> (str, str):
        # Default choices
        if not model:
            if mode == "reasoning":
                model = "deepseek-r1"
            elif mode == "coding":
                model = "qwen-coder"
            else:
                model = "llama-3"
                
        model = model.lower()
        
        # Mapping to providers based on keys and prefixes
        if "gpt" in model or model.startswith("o1") or model.startswith("o3"):
            return "openai", model if model else "gpt-4o-mini"
        elif "deepseek-r" in model or "deepseek-reasoner" in model:
            if self.deepseek_key:
                return "deepseek", "deepseek-reasoner"
            return "ollama", "deepseek-r1"
        elif "deepseek" in model:
            if self.deepseek_key:
                return "deepseek", "deepseek-chat"
            return "ollama", "deepseek"
        
        # If API keys exist, prioritize Cloud
        if self.openai_key:
            return "openai", "gpt-4o-mini"
        
        return "ollama", model

    async def _call_openai(self, messages: list, model: str) -> Dict[str, Any]:
        async with httpx.AsyncClient(timeout=60.0) as client:
            headers = {"Authorization": f"Bearer {self.openai_key}", "Content-Type": "application/json"}
            payload = {"model": model, "messages": messages, "temperature": 0.7}
            response = await client.post("https://api.openai.com/v1/chat/completions", json=payload, headers=headers)
            response.raise_for_status()
            res_json = response.json()
            content = res_json["choices"][0]["message"]["content"]
            return {"content": content, "thinking": None}

    async def _stream_openai(self, messages: list, model: str) -> AsyncGenerator[str, None]:
        async with httpx.AsyncClient(timeout=60.0) as client:
            headers = {"Authorization": f"Bearer {self.openai_key}", "Content-Type": "application/json"}
            payload = {"model": model, "messages": messages, "temperature": 0.7, "stream": True}
            async with client.stream("POST", "https://api.openai.com/v1/chat/completions", json=payload, headers=headers) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str.strip() == "[DONE]":
                            break
                        try:
                            data_json = json.loads(data_str)
                            chunk = data_json["choices"][0]["delta"].get("content", "")
                            if chunk:
                                yield chunk
                        except Exception:
                            continue

    async def _call_deepseek(self, messages: list, model: str) -> Dict[str, Any]:
        async with httpx.AsyncClient(timeout=60.0) as client:
            headers = {"Authorization": f"Bearer {self.deepseek_key}", "Content-Type": "application/json"}
            payload = {"model": model, "messages": messages, "temperature": 0.6}
            response = await client.post("https://api.deepseek.com/v1/chat/completions", json=payload, headers=headers)
            response.raise_for_status()
            res_json = response.json()
            choice = res_json["choices"][0]["message"]
            content = choice["content"]
            thinking = choice.get("reasoning_content", None)
            return {"content": content, "thinking": thinking}

    async def _stream_deepseek(self, messages: list, model: str) -> AsyncGenerator[str, None]:
        async with httpx.AsyncClient(timeout=60.0) as client:
            headers = {"Authorization": f"Bearer {self.deepseek_key}", "Content-Type": "application/json"}
            payload = {"model": model, "messages": messages, "temperature": 0.6, "stream": True}
            async with client.stream("POST", "https://api.deepseek.com/v1/chat/completions", json=payload, headers=headers) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str.strip() == "[DONE]":
                            break
                        try:
                            data_json = json.loads(data_str)
                            delta = data_json["choices"][0]["delta"]
                            
                            # Handle thinking token stream vs normal token stream
                            thinking_chunk = delta.get("reasoning_content", "")
                            content_chunk = delta.get("content", "")
                            
                            if thinking_chunk:
                                # Prepend special tags for frontend
                                yield f"__THINK_CHUNK__:{thinking_chunk}"
                            elif content_chunk:
                                yield content_chunk
                        except Exception:
                            continue

    async def _call_ollama(self, messages: list, model: str) -> Dict[str, Any]:
        async with httpx.AsyncClient(timeout=60.0) as client:
            # Format messages for Ollama format
            payload = {"model": model, "messages": messages, "stream": False, "options": {"temperature": 0.7}}
            response = await client.post(f"{self.ollama_url}/api/chat", json=payload)
            response.raise_for_status()
            res_json = response.json()
            content = res_json["message"]["content"]
            
            # Simple parser if Ollama returned thinking tags inside content
            thinking = None
            if "<think>" in content and "</think>" in content:
                parts = content.split("</think>")
                thinking = parts[0].replace("<think>", "").strip()
                content = "".join(parts[1:]).strip()
                
            return {"content": content, "thinking": thinking}

    async def _stream_ollama(self, messages: list, model: str) -> AsyncGenerator[str, None]:
        async with httpx.AsyncClient(timeout=60.0) as client:
            payload = {"model": model, "messages": messages, "stream": True, "options": {"temperature": 0.7}}
            async with client.stream("POST", f"{self.ollama_url}/api/chat", json=payload) as response:
                response.raise_for_status()
                
                in_thinking = False
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    try:
                        data_json = json.loads(line)
                        chunk = data_json["message"].get("content", "")
                        
                        # Handle inline think tag streaming converter
                        if "<think>" in chunk:
                            in_thinking = True
                            chunk = chunk.replace("<think>", "")
                            
                        if "</think>" in chunk:
                            in_thinking = False
                            parts = chunk.split("</think>")
                            if parts[0]:
                                yield f"__THINK_CHUNK__:{parts[0]}"
                            chunk = parts[1]
                            
                        if in_thinking:
                            yield f"__THINK_CHUNK__:{chunk}"
                        else:
                            yield chunk
                    except Exception:
                        continue

    # Fallback mockup responses for immediate testing without API keys / Ollama
    async def _generate_mock_response(self, messages: list, mode: str, error_log: str = "") -> Dict[str, Any]:
        await asyncio.sleep(1.0)
        last_user_message = messages[-1]["content"] if messages else "Hello"
        
        # Simple rule-based mock responses
        if mode == "reasoning":
            thinking = f"1. Parsed user request: '{last_user_message}'\n2. Resolved mode: reasoning fallback\n3. Generated appropriate responsive answer based on logic."
            content = f"This is a demonstration of MOD AI's reasoning mode.\n\nHere is a structured breakdown matching your request:\n- **Analysis**: The query details are processed.\n- **Resolution**: Since local/cloud models are not running, a mocked reasoning agent was active.\n- **Conclusion**: Setup your API keys or local Ollama configurations in the settings panel to enable live responses."
            return {"content": content, "thinking": thinking}
        elif mode == "coding":
            content = (
                "```python\n"
                "# Generated by MOD AI (Mock coding adapter)\n"
                "def solve_problem(data):\n"
                "    \"\"\"\n"
                "    Processes user data and returns key results.\n"
                "    \"\"\"\n"
                "    result = [x * 2 for x in data if x % 2 == 0]\n"
                "    return result\n"
                "\n"
                "# Example execution\n"
                "print(solve_problem([1, 2, 3, 4, 5, 6])) # Output: [4, 8, 12]\n"
                "```\n\nTo run actual code generation, configure your AI keys in settings."
            )
            return {"content": content, "thinking": None}
        else:
            info = f" (Note: API failed or keys not set. {error_log})" if error_log else ""
            content = f"Hello! This is a mock response from MOD AI. I received your message: \"{last_user_message}\".{info}\n\nTo unlock the full capabilities of Llama 3, Qwen, DeepSeek, and Whisper, please add your keys to the `.env` file or connect a local Ollama server."
            return {"content": content, "thinking": None}

    async def _stream_mock_response(self, messages: list, mode: str, error_log: str = "") -> AsyncGenerator[str, None]:
        response = await self._generate_mock_response(messages, mode, error_log)
        
        # Stream the thinking content first if it exists
        if response["thinking"]:
            yield "__THINK_CHUNK__:<thinking>\n"
            for word in response["thinking"].split(" "):
                await asyncio.sleep(0.05)
                yield f"__THINK_CHUNK__:{word} "
            yield "__THINK_CHUNK__:\n</thinking>\n\n"
            
        # Stream main content
        for word in response["content"].split(" "):
            await asyncio.sleep(0.04)
            yield f"{word} "

ai_service = AIService()
