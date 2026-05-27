from typing import Annotated
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from ..database import get_db
from ..config import get_settings, Settings
from ..repositories.interfaces import (
    IUserRepository,
    IConversationRepository,
    IMessageRepository,
    IMemoryRepository,
    IMemoryEventRepository,
    IPersonaProfileRepository,
    ITaskRepository,
    ISummaryRepository
)
from ..repositories.user_repository import UserRepository
from ..repositories.conversation_repository import ConversationRepository
from ..repositories.message_repository import MessageRepository
from ..repositories.memory_repository import MemoryRepository
from ..repositories.memory_event_repository import MemoryEventRepository
from ..repositories.persona_profile_repository import PersonaProfileRepository
from ..repositories.task_repository import TaskRepository
from ..repositories.summary_repository import SummaryRepository
from ..services.interfaces import (
    ILLMService,
    IChatDomainService,
    IChatApplicationService,
    IMemoryExtractorService,
    IMemoryClassifierService,
    IImportanceScoringService,
    IConflictDetectionService,
    IMemoryEventPipelineService,
    IRetrievalService,
    IContextBuilderService,
    IPersonaService,
    ISummaryService,
    ILifecycleService,
    IMemoryService,
    IMemoryCompressionService
)
from ..services.llm_service import LLMService
from ..services.chat_domain_service import ChatDomainService
from ..services.chat_application_service import ChatApplicationService
from ..services.prompt_service import PromptService
from ..services.memory_extractor_service import MemoryExtractorService
from ..services.memory_classifier_service import MemoryClassifierService
from ..services.importance_scoring_service import ImportanceScoringService
from ..services.conflict_detection_service import ConflictDetectionService
from ..services.memory_event_pipeline_service import MemoryEventPipelineService
from ..services.retrieval_service_v2 import RetrievalServiceV2
from ..services.context_builder_service import ContextBuilderService
from ..services.persona_service import PersonaService
from ..services.summary_service import SummaryService
from ..services.lifecycle_service import LifecycleService
from ..services.memory_service import MemoryService
from ..services.memory_compression_service import MemoryCompressionService
from ..workers.persona_scheduler import get_persona_scheduler


def get_settings_dep() -> Settings:
    return get_settings()


# Singleton services
_llm_service: ILLMService | None = None
_prompt_service: PromptService | None = None


def get_llm_service() -> ILLMService:
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMService()
    return _llm_service


def get_prompt_service() -> PromptService:
    global _prompt_service
    if _prompt_service is None:
        _prompt_service = PromptService()
    return _prompt_service


# Repository factories
def get_user_repository(db: Annotated[AsyncSession, Depends(get_db)]) -> IUserRepository:
    return UserRepository(db)


def get_conversation_repository(db: Annotated[AsyncSession, Depends(get_db)]) -> IConversationRepository:
    return ConversationRepository(db)


def get_message_repository(db: Annotated[AsyncSession, Depends(get_db)]) -> IMessageRepository:
    return MessageRepository(db)


def get_memory_repository(db: Annotated[AsyncSession, Depends(get_db)]) -> IMemoryRepository:
    return MemoryRepository(db)


def get_memory_event_repository(db: Annotated[AsyncSession, Depends(get_db)]) -> IMemoryEventRepository:
    return MemoryEventRepository(db)


def get_persona_profile_repository(db: Annotated[AsyncSession, Depends(get_db)]) -> IPersonaProfileRepository:
    return PersonaProfileRepository(db)


def get_task_repository(db: Annotated[AsyncSession, Depends(get_db)]) -> ITaskRepository:
    return TaskRepository(db)


def get_summary_repository(db: Annotated[AsyncSession, Depends(get_db)]) -> ISummaryRepository:
    return SummaryRepository(db)


# Memory extraction services
def get_memory_extractor_service(
    llm_service: Annotated[ILLMService, Depends(get_llm_service)],
    prompt_service: Annotated[PromptService, Depends(get_prompt_service)],
) -> IMemoryExtractorService:
    return MemoryExtractorService(
        llm_service=llm_service,
        prompt_service=prompt_service
    )


def get_memory_classifier_service(
    llm_service: Annotated[ILLMService, Depends(get_llm_service)],
    prompt_service: Annotated[PromptService, Depends(get_prompt_service)],
) -> IMemoryClassifierService:
    return MemoryClassifierService(
        llm_service=llm_service,
        prompt_service=prompt_service
    )


def get_importance_scoring_service(
    llm_service: Annotated[ILLMService, Depends(get_llm_service)],
    prompt_service: Annotated[PromptService, Depends(get_prompt_service)],
) -> IImportanceScoringService:
    return ImportanceScoringService(
        llm_service=llm_service,
        prompt_service=prompt_service
    )


def get_conflict_detection_service(
    llm_service: Annotated[ILLMService, Depends(get_llm_service)],
    prompt_service: Annotated[PromptService, Depends(get_prompt_service)],
) -> IConflictDetectionService:
    return ConflictDetectionService(
        llm_service=llm_service,
        prompt_service=prompt_service
    )


# Memory service (unified memory creation with auto-embedding)
def get_memory_service(
    memory_repository: Annotated[IMemoryRepository, Depends(get_memory_repository)],
    llm_service: Annotated[ILLMService, Depends(get_llm_service)],
) -> IMemoryService:
    return MemoryService(
        memory_repository=memory_repository,
        llm_service=llm_service,
    )


# Persona service
def get_persona_service(
    persona_repo: Annotated[IPersonaProfileRepository, Depends(get_persona_profile_repository)],
    memory_repo: Annotated[IMemoryRepository, Depends(get_memory_repository)],
    task_repo: Annotated[ITaskRepository, Depends(get_task_repository)],
    summary_repo: Annotated[ISummaryRepository, Depends(get_summary_repository)],
    conversation_repo: Annotated[IConversationRepository, Depends(get_conversation_repository)],
    message_repo: Annotated[IMessageRepository, Depends(get_message_repository)],
    llm_service: Annotated[ILLMService, Depends(get_llm_service)],
    prompt_service: Annotated[PromptService, Depends(get_prompt_service)],
) -> IPersonaService:
    return PersonaService(
        persona_repo=persona_repo,
        memory_repo=memory_repo,
        task_repo=task_repo,
        summary_repo=summary_repo,
        conversation_repo=conversation_repo,
        message_repo=message_repo,
        llm_service=llm_service,
        prompt_service=prompt_service
    )


def get_persona_scheduler_instance(
    persona_service: Annotated[IPersonaService, Depends(get_persona_service)],
):
    scheduler = get_persona_scheduler()
    scheduler.set_persona_service(persona_service)
    return scheduler


def get_memory_event_pipeline_service(
    memory_extractor: Annotated[IMemoryExtractorService, Depends(get_memory_extractor_service)],
    memory_classifier: Annotated[IMemoryClassifierService, Depends(get_memory_classifier_service)],
    importance_scorer: Annotated[IImportanceScoringService, Depends(get_importance_scoring_service)],
    conflict_detector: Annotated[IConflictDetectionService, Depends(get_conflict_detection_service)],
    memory_repository: Annotated[IMemoryRepository, Depends(get_memory_repository)],
    memory_event_repository: Annotated[IMemoryEventRepository, Depends(get_memory_event_repository)],
    memory_service: Annotated[IMemoryService, Depends(get_memory_service)],
    persona_scheduler=Depends(get_persona_scheduler_instance),
) -> IMemoryEventPipelineService:
    return MemoryEventPipelineService(
        memory_extractor=memory_extractor,
        memory_classifier=memory_classifier,
        importance_scorer=importance_scorer,
        conflict_detector=conflict_detector,
        memory_repository=memory_repository,
        memory_event_repository=memory_event_repository,
        memory_service=memory_service,
        persona_scheduler=persona_scheduler,
    )


# Retrieval service (V2 with reranking, diversity, recency)
def get_retrieval_service(
    llm_service: Annotated[ILLMService, Depends(get_llm_service)],
    memory_repository: Annotated[IMemoryRepository, Depends(get_memory_repository)],
) -> IRetrievalService:
    return RetrievalServiceV2(
        llm_service=llm_service,
        memory_repository=memory_repository
    )


# Domain service
def get_chat_domain_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    conversation_repo: Annotated[IConversationRepository, Depends(get_conversation_repository)],
    message_repo: Annotated[IMessageRepository, Depends(get_message_repository)],
    user_repo: Annotated[IUserRepository, Depends(get_user_repository)],
) -> IChatDomainService:
    return ChatDomainService(
        conversation_repo=conversation_repo,
        message_repo=message_repo,
        user_repo=user_repo
    )


# Context builder service
def get_context_builder_service(
    persona_repo: Annotated[IPersonaProfileRepository, Depends(get_persona_profile_repository)],
    memory_repo: Annotated[IMemoryRepository, Depends(get_memory_repository)],
    task_repo: Annotated[ITaskRepository, Depends(get_task_repository)],
    summary_repo: Annotated[ISummaryRepository, Depends(get_summary_repository)],
    retrieval_service: Annotated[IRetrievalService, Depends(get_retrieval_service)],
    chat_domain_service: Annotated[IChatDomainService, Depends(get_chat_domain_service)],
) -> IContextBuilderService:
    return ContextBuilderService(
        persona_repo=persona_repo,
        memory_repo=memory_repo,
        task_repo=task_repo,
        summary_repo=summary_repo,
        retrieval_service=retrieval_service,
        chat_domain_service=chat_domain_service
    )


# Application service
def get_chat_application_service(
    chat_domain_service: Annotated[IChatDomainService, Depends(get_chat_domain_service)],
    llm_service: Annotated[ILLMService, Depends(get_llm_service)],
    context_builder_service: Annotated[IContextBuilderService, Depends(get_context_builder_service)],
    memory_pipeline_service: Annotated[IMemoryEventPipelineService, Depends(get_memory_event_pipeline_service)],
    message_repository: Annotated[IMessageRepository, Depends(get_message_repository)],
    persona_service: Annotated[IPersonaService, Depends(get_persona_service)],
) -> IChatApplicationService:
    return ChatApplicationService(
        chat_domain_service=chat_domain_service,
        llm_service=llm_service,
        context_builder_service=context_builder_service,
        memory_pipeline_service=memory_pipeline_service,
        message_repository=message_repository,
        persona_service=persona_service,
    )


# Summary service
def get_summary_service(
    summary_repo: Annotated[ISummaryRepository, Depends(get_summary_repository)],
    conversation_repo: Annotated[IConversationRepository, Depends(get_conversation_repository)],
    message_repo: Annotated[IMessageRepository, Depends(get_message_repository)],
    memory_repo: Annotated[IMemoryRepository, Depends(get_memory_repository)],
    llm_service: Annotated[ILLMService, Depends(get_llm_service)],
    prompt_service: Annotated[PromptService, Depends(get_prompt_service)],
) -> ISummaryService:
    return SummaryService(
        summary_repo=summary_repo,
        conversation_repo=conversation_repo,
        message_repo=message_repo,
        memory_repo=memory_repo,
        llm_service=llm_service,
        prompt_service=prompt_service
    )


# Lifecycle service
def get_lifecycle_service(
    memory_repo: Annotated[IMemoryRepository, Depends(get_memory_repository)],
    memory_event_repo: Annotated[IMemoryEventRepository, Depends(get_memory_event_repository)],
):
    return LifecycleService(
        memory_repo=memory_repo,
        memory_event_repo=memory_event_repo
    )


# Memory compression service
def get_memory_compression_service(
    memory_repository: Annotated[IMemoryRepository, Depends(get_memory_repository)],
    memory_event_repository: Annotated[IMemoryEventRepository, Depends(get_memory_event_repository)],
    memory_service: Annotated[IMemoryService, Depends(get_memory_service)],
    llm_service: Annotated[ILLMService, Depends(get_llm_service)],
    prompt_service: Annotated[PromptService, Depends(get_prompt_service)],
) -> IMemoryCompressionService:
    return MemoryCompressionService(
        memory_repository=memory_repository,
        memory_event_repository=memory_event_repository,
        memory_service=memory_service,
        llm_service=llm_service,
        prompt_service=prompt_service,
    )
