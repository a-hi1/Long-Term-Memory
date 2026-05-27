from typing import AsyncGenerator, List, Dict, Any
import json
import logging
import asyncio
from zhipuai import ZhipuAI
from ..config import get_settings
from .interfaces import ILLMService

logger = logging.getLogger(__name__)
settings = get_settings()


class LLMService(ILLMService):
    def __init__(self):
        self.client = ZhipuAI(api_key=settings.ZHIPUAI_API_KEY)
    
    async def chat_stream(self, messages: List[Dict[str, str]]) -> AsyncGenerator[str, None]:
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: self.client.chat.completions.create(
                model="glm-4-flash",
                messages=messages,
                stream=True,
            )
        )
        
        queue: asyncio.Queue = asyncio.Queue()
        _sentinel = object()
        
        def _consume():
            try:
                for chunk in response:
                    content = chunk.choices[0].delta.content
                    if content:
                        asyncio.run_coroutine_threadsafe(queue.put(content), loop)
            finally:
                asyncio.run_coroutine_threadsafe(queue.put(_sentinel), loop)
        
        loop.run_in_executor(None, _consume)
        
        while True:
            item = await queue.get()
            if item is _sentinel:
                break
            yield item
    
    async def chat(self, messages: List[Dict[str, str]]) -> str:
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: self.client.chat.completions.create(
                model="glm-4-flash",
                messages=messages,
                stream=False,
            )
        )
        return response.choices[0].message.content
    
    async def chat_json(self, messages: List[Dict[str, str]]) -> Dict[str, Any]:
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: self.client.chat.completions.create(
                model="glm-4-flash",
                messages=messages,
                stream=False,
                response_format={"type": "json_object"},
            )
        )
        content = response.choices[0].message.content
        return json.loads(content)
    
    async def get_embedding(self, text: str) -> List[float]:
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: self.client.embeddings.create(
                model="embedding-3",
                input=text,
            )
        )
        return response.data[0].embedding
