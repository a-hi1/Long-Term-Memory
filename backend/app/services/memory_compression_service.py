import uuid
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional
from collections import defaultdict

from .interfaces import IMemoryCompressionService, ILLMService, IMemoryService
from ..repositories.interfaces import IMemoryRepository, IMemoryEventRepository
from ..models import Memory, MemoryEvent, MemoryStatus, MemoryType, MemoryCategory, MemoryEventType
from ..services.prompt_service import PromptService
from ..config import get_settings

logger = logging.getLogger(__name__)

COMPRESSED_TITLE_PREFIX = "[Compressed]"

VALID_MEMORY_TYPES = {t.value for t in MemoryType}
VALID_CATEGORIES = {c.value for c in MemoryCategory}


class MemoryCompressionService(IMemoryCompressionService):

    def __init__(
        self,
        memory_repository: IMemoryRepository,
        memory_event_repository: IMemoryEventRepository,
        memory_service: IMemoryService,
        llm_service: ILLMService,
        prompt_service: PromptService,
    ):
        self.memory_repo = memory_repository
        self.memory_event_repo = memory_event_repository
        self.memory_service = memory_service
        self.llm_service = llm_service
        self.prompt_service = prompt_service
        self.settings = get_settings()

    async def compress_user_memories(self, user_id: str) -> Dict[str, Any]:
        settings = self.settings
        if not settings.COMPRESSION_ENABLED:
            return {"skipped": True, "reason": "compression disabled"}

        logger.info(f"[Compression] Starting compression for user {user_id}")

        cutoff = datetime.now(timezone.utc) - timedelta(days=settings.COMPRESSION_MIN_MEMORY_AGE_DAYS)
        all_memories = await self.memory_repo.get_by_user_id(
            user_id=user_id,
            include_archived=False,
            limit=settings.COMPRESSION_MAX_MEMORIES_PER_RUN,
        )

        candidates = [
            m for m in all_memories
            if m.status == MemoryStatus.ACTIVE
            and m.embedding is not None
            and not (m.title and m.title.startswith(COMPRESSED_TITLE_PREFIX))
            and m.created_at and m.created_at < cutoff
        ]

        if len(candidates) < settings.COMPRESSION_MIN_CLUSTER_SIZE:
            logger.info(f"[Compression] Not enough candidates ({len(candidates)}) for user {user_id}")
            return {"skipped": True, "reason": "not_enough_candidates", "candidate_count": len(candidates)}

        type_groups: Dict[str, List[Memory]] = defaultdict(list)
        for m in candidates:
            type_val = m.memory_type.value if hasattr(m.memory_type, "value") else str(m.memory_type)
            type_groups[type_val].append(m)

        total_clusters = 0
        total_compressed = 0
        total_archived = 0
        errors = []

        for type_val, memories in type_groups.items():
            if len(memories) < settings.COMPRESSION_MIN_CLUSTER_SIZE:
                continue

            clusters = await self._find_compression_clusters(
                memories=memories,
                similarity_threshold=settings.COMPRESSION_SIMILARITY_THRESHOLD,
                min_size=settings.COMPRESSION_MIN_CLUSTER_SIZE,
                max_size=settings.COMPRESSION_MAX_CLUSTER_SIZE,
            )

            for cluster in clusters:
                try:
                    compressed = await self._compress_cluster(user_id, cluster)
                    if compressed:
                        total_clusters += 1
                        total_compressed += 1
                        total_archived += len(cluster)
                except Exception as e:
                    logger.error(f"[Compression] Failed to compress cluster: {e}", exc_info=True)
                    errors.append(str(e))

        result = {
            "user_id": user_id,
            "clusters_compressed": total_clusters,
            "compressed_memories_created": total_compressed,
            "original_memories_archived": total_archived,
            "errors": errors,
        }
        logger.info(
            f"[Compression] Completed for user {user_id}: "
            f"{total_clusters} clusters, {total_compressed} compressed, {total_archived} archived"
        )
        return result

    async def compress_single_cluster(self, user_id: str, memory_ids: List[str]) -> Optional[Memory]:
        memories = []
        for mid in memory_ids:
            m = await self.memory_repo.get_by_id(mid)
            if m and m.user_id == user_id and m.status == MemoryStatus.ACTIVE:
                memories.append(m)

        if len(memories) < 2:
            logger.warning(f"[Compression] Not enough valid memories for single cluster compression")
            return None

        return await self._compress_cluster(user_id, memories)

    async def _find_compression_clusters(
        self,
        memories: List[Memory],
        similarity_threshold: float,
        min_size: int,
        max_size: int,
    ) -> List[List[Memory]]:
        if len(memories) < min_size:
            return []

        sorted_memories = sorted(memories, key=lambda m: m.importance, reverse=True)
        unvisited = {m.id for m in sorted_memories}
        clusters: List[List[Memory]] = []

        for seed in sorted_memories:
            if seed.id not in unvisited:
                continue

            similar_tuples = await self.memory_repo.find_similar_by_embedding(
                user_id=seed.user_id,
                embedding=seed.embedding,
                limit=max_size * 2,
                min_importance=0.0,
                include_archived=False,
            )

            cluster = [seed]
            unvisited.discard(seed.id)

            for similar_memory, similarity in similar_tuples:
                if len(cluster) >= max_size:
                    break
                if similar_memory.id in unvisited and similarity >= similarity_threshold:
                    if not (similar_memory.title and similar_memory.title.startswith(COMPRESSED_TITLE_PREFIX)):
                        cluster.append(similar_memory)
                        unvisited.discard(similar_memory.id)

            if len(cluster) >= min_size:
                clusters.append(cluster)

        logger.info(f"[Compression] Found {len(clusters)} clusters from {len(memories)} memories")
        return clusters

    async def _compress_cluster(self, user_id: str, cluster: List[Memory]) -> Optional[Memory]:
        cluster.sort(key=lambda m: m.importance, reverse=True)

        memories_text = self._format_memories_for_prompt(cluster)

        try:
            compression_result = await self._llm_compress(cluster, memories_text)
        except Exception as e:
            logger.error(f"[Compression] LLM compression failed: {e}")
            return None

        title = compression_result.get("title", "")
        content = compression_result.get("content", "")
        key_points = compression_result.get("key_points", [])

        if not title or not content:
            logger.warning("[Compression] LLM returned empty title or content")
            return None

        compressed_title = f"{COMPRESSED_TITLE_PREFIX} {title}"

        memory_type = self._parse_memory_type(
            compression_result.get("memory_type"),
            cluster[0].memory_type,
        )
        category = self._parse_category(
            compression_result.get("category"),
            cluster[0].category,
        )
        importance = self._clamp_float(compression_result.get("importance"), cluster[0].importance)
        confidence = max(m.confidence for m in cluster)

        compressed_memory = await self.memory_service.create_memory(
            user_id=user_id,
            title=compressed_title,
            content=content,
            memory_type=memory_type,
            category=category,
            importance=importance,
            confidence=confidence,
            conversation_id=None,
        )

        source_ids = [m.id for m in cluster]
        await self._record_merge_event(compressed_memory, source_ids, key_points)

        for original in cluster:
            await self._archive_original(original, compressed_memory.id)

        logger.info(
            f"[Compression] Compressed {len(cluster)} memories into {compressed_memory.id}: "
            f"'{compressed_title}'"
        )
        return compressed_memory

    async def _llm_compress(self, cluster: List[Memory], memories_text: str) -> Dict[str, Any]:
        prompt = self.prompt_service.format_prompt(
            "memory_compression",
            source_count=str(len(cluster)),
            memories_content=memories_text,
        )

        messages = [
            {"role": "system", "content": "你是一位专业的记忆整合专家，请严格按照 JSON 格式输出。"},
            {"role": "user", "content": prompt},
        ]

        result = await self.llm_service.chat_json(messages)
        return result

    def _format_memories_for_prompt(self, memories: List[Memory]) -> str:
        parts = []
        for i, m in enumerate(memories, 1):
            title = m.title or f"Memory {m.id[:8]}"
            type_val = m.memory_type.value if hasattr(m.memory_type, "value") else str(m.memory_type)
            parts.append(
                f"--- 记忆 {i} ---\n"
                f"标题: {title}\n"
                f"类型: {type_val}\n"
                f"重要性: {m.importance:.2f}\n"
                f"置信度: {m.confidence:.2f}\n"
                f"创建时间: {m.created_at.isoformat() if m.created_at else 'unknown'}\n"
                f"内容: {m.content}\n"
            )
        return "\n".join(parts)

    async def _record_merge_event(
        self,
        compressed_memory: Memory,
        source_ids: List[str],
        key_points: List[str],
    ) -> MemoryEvent:
        event = MemoryEvent(
            id=str(uuid.uuid4()),
            memory_id=compressed_memory.id,
            user_id=compressed_memory.user_id,
            event_type=MemoryEventType.MERGED,
            event_data={
                "source_memory_ids": source_ids,
                "source_count": len(source_ids),
                "compression_type": "semantic_merge",
                "key_points": key_points,
            },
            description=f"Compressed from {len(source_ids)} semantically similar memories",
            created_at=datetime.now(timezone.utc),
        )
        return await self.memory_event_repo.create(event)

    async def _archive_original(self, original: Memory, compressed_id: str) -> None:
        old_status = original.status
        original.status = MemoryStatus.ARCHIVED
        original.updated_at = datetime.now(timezone.utc)
        await self.memory_repo.update(original)

        event = MemoryEvent(
            id=str(uuid.uuid4()),
            memory_id=original.id,
            user_id=original.user_id,
            event_type=MemoryEventType.ARCHIVED,
            event_data={
                "compressed_to": compressed_id,
                "reason": "merged_into_compressed",
                "old_status": old_status.value if old_status else None,
            },
            description=f"Archived after compression into {compressed_id}",
            created_at=datetime.now(timezone.utc),
        )
        await self.memory_event_repo.create(event)

    @staticmethod
    def _parse_memory_type(value: Optional[str], fallback: MemoryType) -> MemoryType:
        if value and value.lower() in VALID_MEMORY_TYPES:
            return MemoryType(value.lower())
        return fallback

    @staticmethod
    def _parse_category(value: Optional[str], fallback: MemoryCategory) -> MemoryCategory:
        if value and value.lower() in VALID_CATEGORIES:
            return MemoryCategory(value.lower())
        return fallback

    @staticmethod
    def _clamp_float(value: Optional[float], fallback: float) -> float:
        if value is None:
            return fallback
        try:
            v = float(value)
            return max(0.0, min(1.0, v))
        except (TypeError, ValueError):
            return fallback
