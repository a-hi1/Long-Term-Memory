from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from sqlalchemy.orm import selectinload
from typing import List, Optional, Tuple
import uuid
import json
import math
from datetime import datetime, timezone
from ..models import (
    Memory, MemoryStatus, MemoryType, MemoryCategory
)
from ..database import is_sqlite
from .interfaces import IMemoryRepository


class MemoryRepository(IMemoryRepository):
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_by_id(self, memory_id: str) -> Optional[Memory]:
        query = select(Memory).where(Memory.id == memory_id).options(
            selectinload(Memory.memory_events)
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()
    
    async def get_by_user_id(
        self, 
        user_id: str, 
        include_archived: bool = False,
        limit: Optional[int] = None,
        offset: int = 0
    ) -> List[Memory]:
        filters = [Memory.user_id == user_id]
        if not include_archived:
            filters.append(Memory.status.in_([MemoryStatus.ACTIVE, MemoryStatus.PINNED]))
        
        query = select(Memory).where(
            and_(*filters)
        ).order_by(Memory.importance.desc(), Memory.created_at.desc())
        
        if limit is not None:
            query = query.limit(limit).offset(offset)
        
        result = await self.db.execute(query)
        return list(result.scalars().all())
    
    async def create(self, memory: Memory) -> Memory:
        if not memory.id:
            memory.id = str(uuid.uuid4())
        self.db.add(memory)
        await self.db.commit()
        await self.db.refresh(memory)
        return memory
    
    async def update(self, memory: Memory) -> Memory:
        await self.db.commit()
        await self.db.refresh(memory)
        return memory

    async def delete(self, memory_id: str) -> bool:
        memory = await self.get_by_id(memory_id)
        if not memory:
            return False
        await self.db.delete(memory)
        await self.db.commit()
        return True
    
    async def find_by_importance(
        self,
        user_id: str,
        min_importance: float = 0.0,
        limit: int = 50
    ) -> List[Memory]:
        query = select(Memory).where(
            and_(
                Memory.user_id == user_id,
                Memory.status.in_([MemoryStatus.ACTIVE, MemoryStatus.PINNED]),
                Memory.importance >= min_importance
            )
        ).order_by(Memory.importance.desc(), Memory.created_at.desc()).limit(limit)
        
        result = await self.db.execute(query)
        return list(result.scalars().all())
    
    async def find_similar_by_embedding(
        self,
        user_id: str,
        embedding: List[float],
        limit: int = 10,
        min_importance: float = 0.0,
        include_archived: bool = False
    ) -> List[Tuple[Memory, float]]:
        filters = [
            Memory.user_id == user_id,
            Memory.embedding.is_not(None),
            Memory.importance >= min_importance
        ]
        if not include_archived:
            filters.append(Memory.status.in_([MemoryStatus.ACTIVE, MemoryStatus.PINNED]))

        if is_sqlite:
            return await self._find_similar_sqlite(filters, embedding, limit)

        distance_col = Memory.embedding.cosine_distance(embedding)
        similarity_col = (1 - distance_col).label("similarity")

        query = select(Memory, similarity_col).where(
            and_(*filters)
        ).order_by(distance_col).limit(limit)

        result = await self.db.execute(query)
        rows = result.all()
        return [(row[0], max(0.0, min(1.0, row[1]))) for row in rows]

    async def _find_similar_sqlite(
        self,
        filters: list,
        embedding: List[float],
        limit: int
    ) -> List[Tuple[Memory, float]]:
        query = select(Memory).where(and_(*filters))
        result = await self.db.execute(query)
        memories = list(result.scalars().all())

        scored: List[Tuple[Memory, float]] = []
        for m in memories:
            try:
                vec = json.loads(m.embedding) if isinstance(m.embedding, str) else m.embedding
                if vec:
                    sim = self._cosine_similarity(embedding, vec)
                    scored.append((m, max(0.0, min(1.0, sim))))
            except (json.JSONDecodeError, TypeError):
                continue

        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:limit]

    @staticmethod
    def _cosine_similarity(a: List[float], b: List[float]) -> float:
        if len(a) != len(b):
            min_len = min(len(a), len(b))
            a, b = a[:min_len], b[:min_len]
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)
    
    async def find_by_type(
        self,
        user_id: str,
        memory_type: MemoryType,
        limit: int = 50
    ) -> List[Memory]:
        query = select(Memory).where(
            and_(
                Memory.user_id == user_id,
                Memory.memory_type == memory_type,
                Memory.status.in_([MemoryStatus.ACTIVE, MemoryStatus.PINNED])
            )
        ).order_by(Memory.importance.desc(), Memory.created_at.desc()).limit(limit)
        
        result = await self.db.execute(query)
        return list(result.scalars().all())
    
    async def find_by_category(
        self,
        user_id: str,
        category: MemoryCategory,
        limit: int = 50
    ) -> List[Memory]:
        query = select(Memory).where(
            and_(
                Memory.user_id == user_id,
                Memory.category == category,
                Memory.status.in_([MemoryStatus.ACTIVE, MemoryStatus.PINNED])
            )
        ).order_by(Memory.importance.desc(), Memory.created_at.desc()).limit(limit)
        
        result = await self.db.execute(query)
        return list(result.scalars().all())
    
    async def archive(self, memory_id: str) -> Optional[Memory]:
        memory = await self.get_by_id(memory_id)
        if memory:
            memory.status = MemoryStatus.ARCHIVED
            memory.updated_at = datetime.now(timezone.utc)
            await self.db.commit()
            await self.db.refresh(memory)
        return memory
    
    async def mark_accessed(self, memory_id: str) -> Optional[Memory]:
        memory = await self.get_by_id(memory_id)
        if memory:
            memory.usage_count = (memory.usage_count or 0) + 1
            memory.last_used_at = datetime.now(timezone.utc)
            memory.updated_at = datetime.now(timezone.utc)
            await self.db.commit()
            await self.db.refresh(memory)
        return memory

    async def find_by_embedding_status(
        self, embedding_status: str, limit: int = 20
    ) -> List[Memory]:
        query = select(Memory).where(
            and_(
                Memory.embedding_status == embedding_status,
                Memory.status.in_([MemoryStatus.ACTIVE, MemoryStatus.PINNED]),
            )
        ).order_by(Memory.created_at.asc()).limit(limit)

        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_embedding_status_counts(self, user_id: str) -> dict:
        query = select(
            Memory.embedding_status,
            func.count(Memory.id).label("count")
        ).where(
            Memory.user_id == user_id
        ).group_by(Memory.embedding_status)

        result = await self.db.execute(query)
        rows = result.all()
        counts = {row[0]: row[1] for row in rows}
        total = sum(counts.values())
        return {
            "total": total,
            "success": counts.get("success", 0),
            "pending": counts.get("pending", 0),
            "failed": counts.get("failed", 0),
        }
