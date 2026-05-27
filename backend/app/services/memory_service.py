import uuid
import json
import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional
from .interfaces import IMemoryService, ILLMService
from ..repositories.interfaces import IMemoryRepository
from ..models import Memory, MemoryType, MemoryCategory, MemoryStatus, EmbeddingStatus
from ..database import is_sqlite
from ..config import get_settings

logger = logging.getLogger(__name__)


class MemoryService(IMemoryService):
    def __init__(
        self,
        memory_repository: IMemoryRepository,
        llm_service: ILLMService,
    ):
        self.memory_repository = memory_repository
        self.llm_service = llm_service

    async def create_memory(
        self,
        user_id: str,
        title: str,
        content: str,
        memory_type: MemoryType,
        category: MemoryCategory,
        importance: float = 0.5,
        confidence: float = 0.8,
        conversation_id: Optional[str] = None,
    ) -> Memory:
        memory = Memory(
            id=str(uuid.uuid4()),
            user_id=user_id,
            conversation_id=conversation_id,
            title=title,
            content=content,
            memory_type=memory_type,
            category=category,
            importance=importance,
            confidence=confidence,
            status=MemoryStatus.ACTIVE,
            usage_count=0,
            decay_score=0.0,
            embedding_status=EmbeddingStatus.PENDING.value,
            embedding_retry_count=0,
            embedding_last_error=None,
            embedding_generated_at=None,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        success = await self._generate_embedding_with_retry(memory)
        if not success:
            logger.warning(
                f"Memory {memory.id} created but embedding generation failed after retries. "
                f"Status: {memory.embedding_status}"
            )

        memory = await self.memory_repository.create(memory)
        logger.info(
            f"Created memory: {memory.id} - {memory.title} "
            f"[embedding_status={memory.embedding_status}]"
        )
        return memory

    async def update_memory_embedding(self, memory: Memory) -> Memory:
        memory.embedding_status = EmbeddingStatus.PENDING.value
        memory.embedding_retry_count = 0
        memory.embedding_last_error = None

        success = await self._generate_embedding_with_retry(memory)
        memory = await self.memory_repository.update(memory)
        logger.info(
            f"Updated embedding for memory: {memory.id} "
            f"[status={memory.embedding_status}]"
        )
        return memory

    async def _generate_embedding_with_retry(self, memory: Memory) -> bool:
        settings = get_settings()
        max_retries = settings.EMBEDDING_MAX_RETRIES
        retry_delay = settings.EMBEDDING_RETRY_DELAY

        for attempt in range(max_retries):
            try:
                full_text = f"Title: {memory.title}\nContent: {memory.content}"
                embedding_list = await self.llm_service.get_embedding(full_text)

                if not embedding_list or len(embedding_list) == 0:
                    raise ValueError("Empty embedding returned from LLM service")

                if is_sqlite:
                    memory.embedding = json.dumps(embedding_list)
                else:
                    memory.embedding = embedding_list

                memory.embedding_status = EmbeddingStatus.SUCCESS.value
                memory.embedding_retry_count = attempt
                memory.embedding_last_error = None
                memory.embedding_generated_at = datetime.now(timezone.utc)

                logger.info(
                    f"Generated embedding for memory {memory.id} "
                    f"on attempt {attempt + 1}/{max_retries} "
                    f"[dim={len(embedding_list)}]"
                )
                return True

            except Exception as e:
                error_msg = f"{type(e).__name__}: {str(e)}"
                memory.embedding_retry_count = attempt + 1
                memory.embedding_last_error = error_msg[:500]

                logger.error(
                    f"Embedding generation failed for memory {memory.id} "
                    f"[attempt {attempt + 1}/{max_retries}]: {error_msg}"
                )

                if attempt < max_retries - 1:
                    delay = retry_delay * (2 ** attempt)
                    logger.info(f"Retrying embedding for memory {memory.id} in {delay:.1f}s")
                    await asyncio.sleep(delay)

        memory.embedding_status = EmbeddingStatus.FAILED.value
        memory.embedding = None
        logger.error(
            f"Embedding generation FAILED permanently for memory {memory.id} "
            f"after {max_retries} attempts. Last error: {memory.embedding_last_error}"
        )
        return False

    async def repair_failed_embeddings(self, batch_size: int = 20) -> dict:
        memories = await self.memory_repository.find_by_embedding_status(
            EmbeddingStatus.FAILED.value, limit=batch_size
        )
        if not memories:
            logger.info("[EmbeddingRepair] No failed embeddings to repair")
            return {"checked": 0, "repaired": 0, "still_failed": 0}

        repaired = 0
        still_failed = 0
        for memory in memories:
            memory.embedding_status = EmbeddingStatus.PENDING.value
            memory.embedding_retry_count = 0
            memory.embedding_last_error = None

            success = await self._generate_embedding_with_retry(memory)
            await self.memory_repository.update(memory)

            if success:
                repaired += 1
            else:
                still_failed += 1

        result = {
            "checked": len(memories),
            "repaired": repaired,
            "still_failed": still_failed,
        }
        logger.info(
            f"[EmbeddingRepair] Checked={result['checked']}, "
            f"repaired={result['repaired']}, still_failed={result['still_failed']}"
        )
        return result

    async def get_embedding_status_summary(self, user_id: str) -> dict:
        return await self.memory_repository.get_embedding_status_counts(user_id)
