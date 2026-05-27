from typing import Callable, Type, TypeVar, Dict, Any
from functools import lru_cache
from sqlalchemy.ext.asyncio import AsyncSession
from ..database import get_db
from ..config import get_settings
from ..repositories.interfaces import (
    IUserRepository,
    IConversationRepository,
    IMessageRepository
)
from ..repositories.user_repository import UserRepository
from ..repositories.conversation_repository import ConversationRepository
from ..repositories.message_repository import MessageRepository
from ..services.interfaces import (
    ILLMService,
    IChatDomainService,
    IChatApplicationService
)
from ..services.llm_service import LLMService
from ..services.chat_domain_service import ChatDomainService
from ..services.chat_application_service import ChatApplicationService

T = TypeVar('T')


class DependencyContainer:
    def __init__(self):
        self._singletons: Dict[Type, Any] = {}
        self._factories: Dict[Type, Callable] = {}
    
    def register_singleton(self, interface: Type[T], instance: T) -> None:
        self._singletons[interface] = instance
    
    def register_factory(self, interface: Type[T], factory: Callable[[], T) -> None:
        self._factories[interface] = factory
    
    def resolve(self, interface: Type[T], db: AsyncSession) -> T:
        if interface in self._singletons:
            return self._singletons[interface]
        
        if interface in self._factories:
            return self._factories[interface](db)
        
        raise ValueError(f"No factory or singleton registered for {interface}")


@lru_cache()
def get_container() -> DependencyContainer:
    container = DependencyContainer()
    
    # Register singletons
    settings = get_settings()
    llm_service = LLMService()
    container.register_singleton(ILLMService, llm_service)
    
    # Register factories
    container.register_factory(
        IUserRepository,
        lambda db: UserRepository(db)
    )
    container.register_factory(
        IConversationRepository,
        lambda db: ConversationRepository(db)
    )
    container.register_factory(
        IMessageRepository,
        lambda db: MessageRepository(db)
    )
    
    def create_chat_domain_service = lambda db: ChatDomainService(
        conversation_repo=container.resolve(IConversationRepository, db),
        message_repo=container.resolve(IMessageRepository, db),
        user_repo=container.resolve(IUserRepository, db)
    )
    container.register_factory(IChatDomainService, create_chat_domain_service)
    
    def create_chat_application_service = lambda db: ChatApplicationService(
        chat_domain_service=container.resolve(IChatDomainService, db),
        llm_service=container.resolve(ILLMService, db)
    )
    container.register_factory(IChatApplicationService, create_chat_application_service)
    
    return container
