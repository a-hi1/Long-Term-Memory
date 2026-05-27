from abc import ABC, abstractmethod
from typing import List, Optional, Tuple
from ..models import (
    Conversation, Message, User, MessageRole,
    Memory, MemoryEvent, PersonaProfile, Task, Summary,
    TaskStatus, SummaryType, MemoryStatus, MemoryType, MemoryCategory
)


class IUserRepository(ABC):
    @abstractmethod
    async def get_by_id(self, user_id: str) -> Optional[User]:
        pass
    
    @abstractmethod
    async def get_by_email(self, email: str) -> Optional[User]:
        pass
    
    @abstractmethod
    async def create(self, user_id: str, email: str) -> User:
        pass

    @abstractmethod
    async def get_all(self) -> List[User]:
        pass


class IConversationRepository(ABC):
    @abstractmethod
    async def get_by_id(self, conversation_id: str, include_messages: bool = False) -> Optional[Conversation]:
        pass
    
    @abstractmethod
    async def get_by_user_id(self, user_id: str) -> List[Conversation]:
        pass
    
    @abstractmethod
    async def create(self, user_id: str, title: str = "New Conversation") -> Conversation:
        pass
    
    @abstractmethod
    async def update(self, conversation: Conversation) -> Conversation:
        pass


class IMessageRepository(ABC):
    @abstractmethod
    async def get_by_id(self, message_id: str) -> Optional[Message]:
        pass
    
    @abstractmethod
    async def get_by_conversation_id(self, conversation_id: str) -> List[Message]:
        pass
    
    @abstractmethod
    async def create(self, conversation_id: str, role: MessageRole, content: str) -> Message:
        pass


class IMemoryRepository(ABC):
    @abstractmethod
    async def get_by_id(self, memory_id: str) -> Optional[Memory]:
        pass
    
    @abstractmethod
    async def get_by_user_id(
        self, 
        user_id: str, 
        include_archived: bool = False,
        limit: Optional[int] = None,
        offset: int = 0
    ) -> List[Memory]:
        pass
    
    @abstractmethod
    async def create(self, memory: Memory) -> Memory:
        pass
    
    @abstractmethod
    async def update(self, memory: Memory) -> Memory:
        pass

    @abstractmethod
    async def delete(self, memory_id: str) -> bool:
        pass
    
    @abstractmethod
    async def find_by_importance(
        self,
        user_id: str,
        min_importance: float = 0.0,
        limit: int = 50
    ) -> List[Memory]:
        pass
    
    @abstractmethod
    async def find_similar_by_embedding(
        self,
        user_id: str,
        embedding: List[float],
        limit: int = 10,
        min_importance: float = 0.0,
        include_archived: bool = False
    ) -> List[Tuple[Memory, float]]:
        pass
    
    @abstractmethod
    async def find_by_type(
        self,
        user_id: str,
        memory_type: MemoryType,
        limit: int = 50
    ) -> List[Memory]:
        pass
    
    @abstractmethod
    async def find_by_category(
        self,
        user_id: str,
        category: MemoryCategory,
        limit: int = 50
    ) -> List[Memory]:
        pass
    
    @abstractmethod
    async def archive(self, memory_id: str) -> Optional[Memory]:
        pass
    
    @abstractmethod
    async def mark_accessed(self, memory_id: str) -> Optional[Memory]:
        pass

    @abstractmethod
    async def find_by_embedding_status(
        self, embedding_status: str, limit: int = 20
    ) -> List[Memory]:
        pass

    @abstractmethod
    async def get_embedding_status_counts(self, user_id: str) -> dict:
        pass


class IMemoryEventRepository(ABC):
    @abstractmethod
    async def get_by_memory_id(self, memory_id: str) -> List[MemoryEvent]:
        pass
    
    @abstractmethod
    async def create(self, event: MemoryEvent) -> MemoryEvent:
        pass


class IPersonaProfileRepository(ABC):
    @abstractmethod
    async def get_by_user_id(self, user_id: str) -> Optional[PersonaProfile]:
        pass
    
    @abstractmethod
    async def create(self, profile: PersonaProfile) -> PersonaProfile:
        pass
    
    @abstractmethod
    async def update(self, profile: PersonaProfile) -> PersonaProfile:
        pass


class ITaskRepository(ABC):
    @abstractmethod
    async def get_by_id(self, task_id: str) -> Optional[Task]:
        pass
    
    @abstractmethod
    async def get_by_user_id(self, user_id: str, status: Optional[TaskStatus] = None) -> List[Task]:
        pass
    
    @abstractmethod
    async def create(self, task: Task) -> Task:
        pass
    
    @abstractmethod
    async def update(self, task: Task) -> Task:
        pass


class ISummaryRepository(ABC):
    @abstractmethod
    async def get_by_id(self, summary_id: str) -> Optional[Summary]:
        pass
    
    @abstractmethod
    async def get_by_user_id(self, user_id: str, summary_type: Optional[SummaryType] = None) -> List[Summary]:
        pass
    
    @abstractmethod
    async def create(self, summary: Summary) -> Summary:
        pass
