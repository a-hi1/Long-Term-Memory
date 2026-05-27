
from abc import ABC, abstractmethod
from typing import Any, AsyncGenerator, List, Dict, Optional, Tuple
from ..models import Conversation, Message, Memory, MemoryType, MemoryCategory
from ..schemas import (
    ExtractedMemoryCandidate,
    MemoryConflictResponse,
    BuiltContext,
    PersonaResponse,
    PersonaUpdate,
    ReflectionResult,
    ContinuityCheck,
    DecayMetrics,
    MemoryAgeAnalysis,
    LifecycleUpdate,
    MemoryConflict,
    MemoryLifecycleSummary,
    MemoryLifecycleEvent,
    BatchOperationResult
)


class ILLMService(ABC):
    @abstractmethod
    async def chat_stream(self, messages: List[Dict[str, str]]) -> AsyncGenerator[str, None]:
        pass
    
    @abstractmethod
    async def chat(self, messages: List[Dict[str, str]]) -> str:
        pass
    
    @abstractmethod
    async def chat_json(self, messages: List[Dict[str, str]]) -> Dict:
        pass
    
    @abstractmethod
    async def get_embedding(self, text: str) -> List[float]:
        pass


class IChatDomainService(ABC):
    @abstractmethod
    async def create_conversation(self, user_id: str, title: str) -> Conversation:
        pass
    
    @abstractmethod
    async def add_user_message(self, conversation_id: str, content: str) -> Message:
        pass
    
    @abstractmethod
    async def add_assistant_message(self, conversation_id: str, content: str) -> Message:
        pass
    
    @abstractmethod
    async def get_conversation(self, conversation_id: str) -> Optional[Conversation]:
        pass
    
    @abstractmethod
    async def get_conversation_messages(self, conversation_id: str) -> List[Message]:
        pass
    
    @abstractmethod
    async def validate_conversation_ownership(self, conversation_id: str, user_id: str) -> bool:
        pass


class IChatApplicationService(ABC):
    @abstractmethod
    async def process_chat_stream(
        self,
        user_id: str,
        message: str,
        conversation_id: Optional[str] = None
    ) -> AsyncGenerator["ChatResult", None]:
        pass


class ChatResult:
    def __init__(self):
        self.type: str
        self.content: Optional[str] = None
        self.conversation_id: Optional[str] = None
        self.message_id: Optional[str] = None
        self.done: bool = False
        self.debug_info: Optional[Dict[str, Any]] = None


class IMemoryExtractorService(ABC):
    @abstractmethod
    async def extract_memories(
        self,
        conversation_history: List[Message],
        latest_message: str
    ) -> List[ExtractedMemoryCandidate]:
        pass


class IMemoryClassifierService(ABC):
    @abstractmethod
    async def classify_memory(
        self,
        title: str,
        content: str
    ) -> Tuple[MemoryType, MemoryCategory]:
        pass


class IImportanceScoringService(ABC):
    @abstractmethod
    async def score_importance(
        self,
        title: str,
        content: str,
        memory_type: MemoryType,
        category: MemoryCategory
    ) -> Tuple[float, float]:
        pass


class IConflictDetectionService(ABC):
    @abstractmethod
    async def detect_conflicts(
        self,
        new_title: str,
        new_content: str,
        new_type: MemoryType,
        new_category: MemoryCategory,
        existing_memories: List[Memory]
    ) -> MemoryConflictResponse:
        pass


class IMemoryEventPipelineService(ABC):
    @abstractmethod
    async def process_message_for_memory(
        self,
        user_id: str,
        conversation_id: str,
        latest_message: str,
        conversation_history: List[Message]
    ) -> List[Memory]:
        pass


class IRetrievalService(ABC):
    @abstractmethod
    async def retrieve_relevant_memories(
        self,
        user_id: str,
        query: str,
        top_k: int = 5,
        include_scores: bool = False
    ):
        pass
    
    @abstractmethod
    async def generate_embedding_for_memory(self, memory_id: str) -> bool:
        pass


class IContextBuilderService(ABC):
    @abstractmethod
    async def build_context(
        self,
        user_id: str,
        current_input: str,
        conversation_id: Optional[str] = None,
        max_tokens: int = 4000,
        top_k_memories: int = 10
    ) -> BuiltContext:
        pass
    
    @abstractmethod
    def count_tokens(self, text: str) -> int:
        pass


class IPersonaService(ABC):
    @abstractmethod
    async def get_persona(self, user_id: str) -> Optional[PersonaResponse]:
        pass
    
    @abstractmethod
    async def update_persona(self, user_id: str, persona_update: PersonaUpdate) -> PersonaResponse:
        pass
    
    @abstractmethod
    async def refresh_persona(self, user_id: str, force: bool = False) -> PersonaResponse:
        pass
    
    @abstractmethod
    async def reflect_on_memories(self, user_id: str, recent_memories: Optional[List[str]] = None) -> ReflectionResult:
        pass
    
    @abstractmethod
    async def check_work_continuity(self, user_id: str) -> ContinuityCheck:
        pass
    
    @abstractmethod
    async def check_project_continuity(self, user_id: str) -> ContinuityCheck:
        pass


class ISummaryService(ABC):
    @abstractmethod
    async def generate_conversation_summary(self, conversation_id: str) -> str:
        pass
    
    @abstractmethod
    async def generate_daily_summary(self, user_id: str, date: Optional[str] = None) -> str:
        pass
    
    @abstractmethod
    async def generate_project_summary(self, user_id: str, project_name: str) -> str:
        pass
    
    @abstractmethod
    async def generate_user_profile_summary(self, user_id: str) -> str:
        pass


class IMemoryService(ABC):
    @abstractmethod
    async def create_memory(
        self,
        user_id: str,
        title: str,
        content: str,
        memory_type: "MemoryType",
        category: "MemoryCategory",
        importance: float = 0.5,
        confidence: float = 0.8,
        conversation_id: Optional[str] = None,
    ) -> "Memory":
        pass

    @abstractmethod
    async def update_memory_embedding(self, memory: "Memory") -> "Memory":
        pass

    @abstractmethod
    async def repair_failed_embeddings(self, batch_size: int = 20) -> Dict[str, Any]:
        pass

    @abstractmethod
    async def get_embedding_status_summary(self, user_id: str) -> dict:
        pass


class IMemoryCompressionService(ABC):
    @abstractmethod
    async def compress_user_memories(self, user_id: str) -> Dict[str, Any]:
        pass

    @abstractmethod
    async def compress_single_cluster(self, user_id: str, memory_ids: List[str]) -> Optional["Memory"]:
        pass


class ILifecycleService(ABC):
    @abstractmethod
    async def calculate_decay_score(self, memory_id: str) -> float:
        pass
    
    @abstractmethod
    async def get_decay_metrics(self, memory_id: str) -> DecayMetrics:
        pass
    
    @abstractmethod
    async def update_all_decay_scores(self, user_id: str) -> BatchOperationResult:
        pass
    
    @abstractmethod
    async def forget_memory(self, memory_id: str) -> Optional[Memory]:
        pass
    
    @abstractmethod
    async def batch_forget(self, user_id: str, decay_threshold: float = 0.9) -> BatchOperationResult:
        pass
    
    @abstractmethod
    async def archive_memory(self, memory_id: str) -> Optional[Memory]:
        pass
    
    @abstractmethod
    async def restore_memory(self, memory_id: str) -> Optional[Memory]:
        pass
    
    @abstractmethod
    async def batch_archive(self, user_id: str, max_age_days: int = 365) -> BatchOperationResult:
        pass
    
    @abstractmethod
    async def pin_memory(self, memory_id: str) -> Optional[Memory]:
        pass
    
    @abstractmethod
    async def unpin_memory(self, memory_id: str) -> Optional[Memory]:
        pass
    
    @abstractmethod
    async def detect_conflicts(self, new_memory_content: str, user_id: str) -> List[MemoryConflict]:
        pass
    
    @abstractmethod
    async def resolve_conflict(self, conflict: MemoryConflict) -> Optional[Memory]:
        pass
    
    @abstractmethod
    async def analyze_memory_age(self, memory_id: str) -> MemoryAgeAnalysis:
        pass
    
    @abstractmethod
    async def transition_status(self, memory_id: str, new_status: str) -> Optional[Memory]:
        pass
    
    @abstractmethod
    async def get_lifecycle_summary(self, user_id: str) -> MemoryLifecycleSummary:
        pass
    
    @abstractmethod
    async def record_lifecycle_event(self, memory_id: str, event_type: str, event_data: Optional[Dict] = None, description: Optional[str] = None) -> MemoryLifecycleEvent:
        pass
