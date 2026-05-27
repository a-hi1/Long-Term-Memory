from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from typing import List, Optional
import uuid
from ..models import Conversation
from .interfaces import IConversationRepository


class ConversationRepository(IConversationRepository):
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_by_id(self, conversation_id: str, include_messages: bool = False) -> Optional[Conversation]:
        query = select(Conversation).where(Conversation.id == conversation_id)
        if include_messages:
            query = query.options(selectinload(Conversation.messages))
        result = await self.db.execute(query)
        return result.scalar_one_or_none()
    
    async def get_by_user_id(self, user_id: str) -> List[Conversation]:
        result = await self.db.execute(
            select(Conversation).where(Conversation.user_id == user_id).order_by(Conversation.updated_at.desc())
        )
        return list(result.scalars().all())
    
    async def create(self, user_id: str, title: str = "New Conversation") -> Conversation:
        conversation = Conversation(
            id=str(uuid.uuid4()),
            user_id=user_id,
            title=title
        )
        self.db.add(conversation)
        await self.db.commit()
        await self.db.refresh(conversation)
        return conversation
    
    async def update(self, conversation: Conversation) -> Conversation:
        await self.db.commit()
        await self.db.refresh(conversation)
        return conversation
