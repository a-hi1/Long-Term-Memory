from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
import uuid
from ..models import MemoryEvent
from .interfaces import IMemoryEventRepository


class MemoryEventRepository(IMemoryEventRepository):
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_by_memory_id(self, memory_id: str) -> List[MemoryEvent]:
        query = select(MemoryEvent).where(
            MemoryEvent.memory_id == memory_id
        ).order_by(MemoryEvent.created_at.desc())
        
        result = await self.db.execute(query)
        return list(result.scalars().all())
    
    async def create(self, event: MemoryEvent) -> MemoryEvent:
        if not event.id:
            event.id = str(uuid.uuid4())
        self.db.add(event)
        await self.db.commit()
        await self.db.refresh(event)
        return event
