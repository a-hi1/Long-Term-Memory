from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional
import uuid
from ..models import Message, MessageRole
from .interfaces import IMessageRepository


class MessageRepository(IMessageRepository):
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_by_id(self, message_id: str) -> Optional[Message]:
        result = await self.db.execute(select(Message).where(Message.id == message_id))
        return result.scalar_one_or_none()
    
    async def get_by_conversation_id(self, conversation_id: str) -> List[Message]:
        result = await self.db.execute(
            select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at)
        )
        return list(result.scalars().all())
    
    async def create(self, conversation_id: str, role: MessageRole, content: str) -> Message:
        message = Message(
            id=str(uuid.uuid4()),
            conversation_id=conversation_id,
            role=role,
            content=content
        )
        self.db.add(message)
        await self.db.commit()
        await self.db.refresh(message)
        return message
