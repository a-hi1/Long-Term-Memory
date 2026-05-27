from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import List, Optional
import uuid
from ..models import Summary, SummaryType
from .interfaces import ISummaryRepository


class SummaryRepository(ISummaryRepository):
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_by_id(self, summary_id: str) -> Optional[Summary]:
        result = await self.db.execute(
            select(Summary).where(Summary.id == summary_id)
        )
        return result.scalar_one_or_none()
    
    async def get_by_user_id(
        self, user_id: str, summary_type: Optional[SummaryType] = None
    ) -> List[Summary]:
        filters = [Summary.user_id == user_id]
        if summary_type is not None:
            filters.append(Summary.summary_type == summary_type)
        
        query = select(Summary).where(and_(*filters)).order_by(Summary.created_at.desc())
        result = await self.db.execute(query)
        return list(result.scalars().all())
    
    async def create(self, summary: Summary) -> Summary:
        if not summary.id:
            summary.id = str(uuid.uuid4())
        self.db.add(summary)
        await self.db.commit()
        await self.db.refresh(summary)
        return summary
