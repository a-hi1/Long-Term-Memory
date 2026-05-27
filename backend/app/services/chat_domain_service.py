from typing import List, Optional
from ..models import Conversation, Message, MessageRole
from ..repositories.interfaces import (
    IConversationRepository,
    IMessageRepository,
    IUserRepository
)
from .interfaces import IChatDomainService


class ChatDomainService(IChatDomainService):
    def __init__(
        self,
        conversation_repo: IConversationRepository,
        message_repo: IMessageRepository,
        user_repo: IUserRepository
    ):
        self.conversation_repo = conversation_repo
        self.message_repo = message_repo
        self.user_repo = user_repo
    
    async def create_conversation(self, user_id: str, title: str) -> Conversation:
        existing_user = await self.user_repo.get_by_id(user_id)
        if not existing_user:
            await self.user_repo.create(user_id, f"{user_id}@demo.com")
        return await self.conversation_repo.create(user_id, title)
    
    async def add_user_message(self, conversation_id: str, content: str) -> Message:
        return await self.message_repo.create(conversation_id, MessageRole.USER, content)
    
    async def add_assistant_message(self, conversation_id: str, content: str) -> Message:
        return await self.message_repo.create(conversation_id, MessageRole.ASSISTANT, content)
    
    async def get_conversation(self, conversation_id: str) -> Optional[Conversation]:
        return await self.conversation_repo.get_by_id(conversation_id, include_messages=False)
    
    async def get_conversation_messages(self, conversation_id: str) -> List[Message]:
        return await self.message_repo.get_by_conversation_id(conversation_id)
    
    async def validate_conversation_ownership(self, conversation_id: str, user_id: str) -> bool:
        conversation = await self.get_conversation(conversation_id)
        if not conversation:
            return False
        return conversation.user_id == user_id
