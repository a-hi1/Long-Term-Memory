import asyncio
from typing import AsyncGenerator, Optional
from .interfaces import (
    IChatApplicationService,
    IChatDomainService,
    ILLMService,
    IContextBuilderService,
    IMemoryEventPipelineService,
    IPersonaService,
    ChatResult
)
from ..repositories.interfaces import IMessageRepository
from ..mappers import DTOConverter
import logging

logger = logging.getLogger(__name__)


class ChatApplicationService(IChatApplicationService):
    def __init__(
        self,
        chat_domain_service: IChatDomainService,
        llm_service: ILLMService,
        context_builder_service: Optional[IContextBuilderService] = None,
        memory_pipeline_service: Optional[IMemoryEventPipelineService] = None,
        message_repository: Optional[IMessageRepository] = None,
        persona_service: Optional[IPersonaService] = None,
    ):
        self.chat_domain_service = chat_domain_service
        self.llm_service = llm_service
        self.context_builder_service = context_builder_service
        self.memory_pipeline_service = memory_pipeline_service
        self.message_repository = message_repository
        self.persona_service = persona_service

    async def process_chat_stream(
        self,
        user_id: str,
        message: str,
        conversation_id: Optional[str] = None
    ) -> AsyncGenerator[ChatResult, None]:
        current_conversation_id = conversation_id

        if conversation_id:
            is_owner = await self.chat_domain_service.validate_conversation_ownership(
                conversation_id, user_id
            )
            if not is_owner:
                raise ValueError("对话不存在或无权访问")
        else:
            conversation = await self.chat_domain_service.create_conversation(
                user_id, title=message[:50]
            )
            current_conversation_id = conversation.id

        await self.chat_domain_service.add_user_message(current_conversation_id, message)

        start_result = ChatResult()
        start_result.type = "conversation_start"
        start_result.conversation_id = current_conversation_id
        start_result.done = False
        yield start_result

        chat_messages = []
        if self.context_builder_service:
            try:
                built_context = await self.context_builder_service.build_context(
                    user_id=user_id,
                    current_input=message,
                    conversation_id=current_conversation_id,
                    max_tokens=4000,
                    top_k_memories=10
                )

                logger.info(f"Built context with {built_context.debug_info.total_tokens} tokens")
                logger.info(f"Context includes: {len(built_context.relevant_memories)} memories, {len(built_context.recent_conversation)} conversation messages")

                chat_messages = [
                    {"role": "system", "content": built_context.assembled_text},
                    {"role": "user", "content": message}
                ]

                retrieval_hits = []
                for mem in built_context.relevant_memories:
                    scores = mem.scores or {}
                    retrieval_hits.append({
                        "memory_id": mem.id,
                        "content": mem.content,
                        "memory_type": mem.memory_type,
                        "importance": mem.importance,
                        "confidence": mem.confidence,
                        "similarity": scores.get("similarity", 0),
                        "combined": scores.get("combined", 0),
                        "recency": scores.get("recency", 0),
                    })

                persona_snapshot = None
                if built_context.persona:
                    persona_snapshot = {
                        "summary": built_context.persona.summary,
                        "communication_style": built_context.persona.communication_style,
                        "interests": built_context.persona.interests,
                    }

                debug_result = ChatResult()
                debug_result.type = "debug"
                debug_result.debug_info = {
                    "retrieval_hits": retrieval_hits,
                    "total_memories_checked": built_context.debug_info.num_memories,
                    "context_tokens": {
                        "total": built_context.debug_info.total_tokens,
                        "persona": built_context.debug_info.persona_tokens,
                        "memories": built_context.debug_info.memories_tokens,
                        "working_memory": built_context.debug_info.working_memory_tokens,
                        "conversation": built_context.debug_info.conversation_tokens,
                    },
                    "persona_snapshot": persona_snapshot,
                    "truncation_details": built_context.debug_info.truncation_details,
                    "context_preview": built_context.assembled_text[:500],
                }
                yield debug_result
            except Exception as e:
                logger.warning(f"Failed to build context: {e}, falling back to basic chat history")
                messages = await self.chat_domain_service.get_conversation_messages(current_conversation_id)
                chat_messages = DTOConverter.to_chat_history(messages)
        else:
            messages = await self.chat_domain_service.get_conversation_messages(current_conversation_id)
            chat_messages = DTOConverter.to_chat_history(messages)

        ai_message_content = ""
        async for chunk in self.llm_service.chat_stream(chat_messages):
            ai_message_content += chunk
            content_result = ChatResult()
            content_result.type = "delta"
            content_result.content = chunk
            content_result.done = False
            yield content_result

        ai_message = await self.chat_domain_service.add_assistant_message(
            current_conversation_id, ai_message_content
        )

        if self.memory_pipeline_service:
            asyncio.create_task(
                self._run_memory_pipeline(
                    user_id=user_id,
                    conversation_id=current_conversation_id,
                    latest_message=message,
                )
            )

        done_result = ChatResult()
        done_result.type = "done"
        done_result.message_id = ai_message.id
        done_result.done = True
        yield done_result

    async def _run_memory_pipeline(
        self,
        user_id: str,
        conversation_id: str,
        latest_message: str,
    ):
        """Delegate memory processing to the unified pipeline."""
        try:
            if len(latest_message.strip()) < 10:
                logger.debug(f"Message too short for memory extraction: {latest_message}")
                return

            logger.info(f"Starting memory pipeline for user {user_id}")

            messages = await self.chat_domain_service.get_conversation_messages(conversation_id)

            created_memories = await self.memory_pipeline_service.process_message_for_memory(
                user_id=user_id,
                conversation_id=conversation_id,
                latest_message=latest_message,
                conversation_history=messages,
            )

            logger.info(f"Memory pipeline completed, {len(created_memories)} memories created")
            logger.info("Persona update delegated to event-driven scheduler (if triggered)")

        except Exception as e:
            logger.error(f"Error in memory pipeline: {e}", exc_info=True)
