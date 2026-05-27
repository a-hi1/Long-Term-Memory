import uuid
import logging
from datetime import datetime, timezone
from typing import List, Optional
from .interfaces import (
    IMemoryEventPipelineService,
    IMemoryExtractorService,
    IMemoryClassifierService,
    IImportanceScoringService,
    IConflictDetectionService,
    IMemoryService
)
from ..repositories.interfaces import (
    IMemoryRepository,
    IMemoryEventRepository
)
from ..models import Memory, MemoryEvent, Message, MemoryStatus, MemoryEventType
from ..schemas import ResolutionAction, ExtractedMemoryCandidate
from ..config import get_settings
from ..workers.persona_scheduler import should_trigger_persona_update

logger = logging.getLogger(__name__)
settings = get_settings()


class MemoryEventPipelineService(IMemoryEventPipelineService):
    """
    End-to-end memory extraction and persistence pipeline.
    Implements: message -> memory extraction -> classification -> 
    importance scoring -> conflict detection -> memory storage
    """
    
    def __init__(
        self,
        memory_extractor: IMemoryExtractorService,
        memory_classifier: IMemoryClassifierService,
        importance_scorer: IImportanceScoringService,
        conflict_detector: IConflictDetectionService,
        memory_repository: IMemoryRepository,
        memory_event_repository: IMemoryEventRepository,
        memory_service: IMemoryService,
        persona_scheduler=None,
    ):
        self.memory_extractor = memory_extractor
        self.memory_classifier = memory_classifier
        self.importance_scorer = importance_scorer
        self.conflict_detector = conflict_detector
        self.memory_repository = memory_repository
        self.memory_event_repository = memory_event_repository
        self.memory_service = memory_service
        self.persona_scheduler = persona_scheduler
    
    async def process_message_for_memory(
        self,
        user_id: str,
        conversation_id: str,
        latest_message: str,
        conversation_history: List[Message]
    ) -> List[Memory]:
        """
        Process a message through the complete memory pipeline.
        Returns list of created/updated memories.
        """
        created_memories: List[Memory] = []
        
        try:
            logger.info("Starting memory extraction pipeline", extra={
                "user_id": user_id,
                "conversation_id": conversation_id
            })
            
            # Step 1: Extract memory candidates from message
            memory_candidates = await self.memory_extractor.extract_memories(
                conversation_history=conversation_history,
                latest_message=latest_message
            )
            
            if not memory_candidates:
                logger.debug("No memory candidates extracted", extra={
                    "user_id": user_id
                })
                return []
            
            logger.info(f"Extracted {len(memory_candidates)} memory candidates", extra={
                "user_id": user_id,
                "candidate_count": len(memory_candidates)
            })
            
            # Get user's existing memories for conflict detection
            existing_memories = await self.memory_repository.get_by_user_id(
                user_id=user_id,
                include_archived=False
            )
            
            # Process each candidate
            for candidate in memory_candidates:
                memory = await self._process_single_candidate(
                    user_id=user_id,
                    conversation_id=conversation_id,
                    candidate=candidate,
                    existing_memories=existing_memories
                )
                
                if memory:
                    created_memories.append(memory)
                    await self._maybe_schedule_persona_update(
                        user_id=user_id,
                        memory=memory,
                        reason="memory_pipeline",
                    )
        
        except Exception as e:
            logger.error(f"Error in memory extraction pipeline: {e}", exc_info=True, extra={
                "user_id": user_id,
                "conversation_id": conversation_id
            })
        
        logger.info(f"Memory pipeline completed, {len(created_memories)} memories processed", extra={
            "user_id": user_id,
            "created_count": len(created_memories)
        })
        
        return created_memories
    
    async def _process_single_candidate(
        self,
        user_id: str,
        conversation_id: str,
        candidate: ExtractedMemoryCandidate,
        existing_memories: List[Memory]
    ) -> Optional[Memory]:
        """Process a single memory candidate through the pipeline."""
        # Step 2: Classify memory
        memory_type, category = await self.memory_classifier.classify_memory(
            title=candidate.title,
            content=candidate.content
        )
        
        # Step 3: Score importance
        importance, confidence = await self.importance_scorer.score_importance(
            title=candidate.title,
            content=candidate.content,
            memory_type=memory_type,
            category=category
        )
        
        # Quality threshold checks
        if importance < settings.MIN_MEMORY_IMPORTANCE:
            logger.debug(f"Skipping low importance memory: {importance:.2f}", extra={
                "title": candidate.title
            })
            return None
        
        if confidence < settings.MIN_MEMORY_CONFIDENCE:
            logger.debug(f"Skipping low confidence memory: {confidence:.2f}", extra={
                "title": candidate.title
            })
            return None
        
        logger.debug(f"Memory passed quality checks: importance={importance:.2f}, confidence={confidence:.2f}", extra={
            "title": candidate.title
        })
        
        # Step 4: Detect conflicts
        conflict_response = await self.conflict_detector.detect_conflicts(
            new_title=candidate.title,
            new_content=candidate.content,
            new_type=memory_type,
            new_category=category,
            existing_memories=existing_memories
        )
        
        # Step 5: Resolve conflict and create/update memory
        memory = await self._resolve_conflict_and_save(
            user_id=user_id,
            conversation_id=conversation_id,
            title=candidate.title,
            content=candidate.content,
            memory_type=memory_type,
            category=category,
            importance=importance,
            confidence=confidence,
            conflict_response=conflict_response
        )
        
        return memory
    
    async def _resolve_conflict_and_save(
        self,
        user_id: str,
        conversation_id: str,
        title: str,
        content: str,
        memory_type,
        category,
        importance: float,
        confidence: float,
        conflict_response
    ) -> Optional[Memory]:
        """Resolve conflict and save memory based on resolution action."""
        memory: Optional[Memory] = None
        
        if conflict_response.resolution_action == ResolutionAction.KEEP_BOTH or not conflict_response.has_conflict:
            memory = await self.memory_service.create_memory(
                user_id=user_id,
                title=title,
                content=content,
                memory_type=memory_type,
                category=category,
                importance=importance,
                confidence=confidence,
                conversation_id=conversation_id,
            )
            await self._create_memory_event(memory, MemoryEventType.CREATED, "Extracted from conversation")
        
        elif conflict_response.resolution_action == ResolutionAction.REPLACE:
            if conflict_response.conflicting_memory_id:
                old_memory = await self.memory_repository.get_by_id(conflict_response.conflicting_memory_id)
                if old_memory:
                    old_memory.status = MemoryStatus.ARCHIVED
                    await self.memory_repository.update(old_memory)
                    await self._create_memory_event(old_memory, MemoryEventType.ARCHIVED, "Replaced with newer memory")
            
            memory = await self.memory_service.create_memory(
                user_id=user_id,
                title=title,
                content=content,
                memory_type=memory_type,
                category=category,
                importance=importance,
                confidence=confidence,
                conversation_id=conversation_id,
            )
            await self._create_memory_event(memory, MemoryEventType.CREATED, "Replaced older conflicting memory")
        
        elif conflict_response.resolution_action == ResolutionAction.UPDATE_OLD:
            if conflict_response.conflicting_memory_id:
                old_memory = await self.memory_repository.get_by_id(conflict_response.conflicting_memory_id)
                if old_memory:
                    old_memory.content = self._merge_memory_contents(old_memory.content, content)
                    old_memory.title = title if title else old_memory.title
                    old_memory.importance = max(old_memory.importance, importance)
                    old_memory.confidence = max(old_memory.confidence, confidence)
                    old_memory.updated_at = datetime.now(timezone.utc)
                    memory = await self.memory_service.update_memory_embedding(old_memory)
                    await self._create_memory_event(memory, MemoryEventType.UPDATED, conflict_response.reasoning)
        
        elif conflict_response.resolution_action == ResolutionAction.ARCHIVE_OLD:
            if conflict_response.conflicting_memory_id:
                old_memory = await self.memory_repository.get_by_id(conflict_response.conflicting_memory_id)
                if old_memory:
                    old_memory.status = MemoryStatus.ARCHIVED
                    await self.memory_repository.update(old_memory)
                    await self._create_memory_event(old_memory, MemoryEventType.ARCHIVED, conflict_response.reasoning)
            
            memory = await self.memory_service.create_memory(
                user_id=user_id,
                title=title,
                content=content,
                memory_type=memory_type,
                category=category,
                importance=importance,
                confidence=confidence,
                conversation_id=conversation_id,
            )
            await self._create_memory_event(memory, MemoryEventType.CREATED, conflict_response.reasoning)
        
        if memory:
            logger.debug(f"Memory saved: {memory.title}", extra={
                "memory_id": memory.id,
                "importance": memory.importance,
                "confidence": memory.confidence
            })
        
        return memory
    
    def _merge_memory_contents(self, old_content: str, new_content: str) -> str:
        """
        Smart merge of memory contents.
        If new content seems to be an update, append it.
        Otherwise, keep the longer/more complete content.
        """
        # Simple heuristic: if new content is longer, prefer it
        if len(new_content) > len(old_content) * 0.5:
            return new_content
        # If old content is much longer, keep it
        if len(old_content) > len(new_content) * 1.5:
            return old_content
        # Otherwise, combine both
        return f"{old_content}\n\n[Updated]: {new_content}"

    async def _maybe_schedule_persona_update(
        self,
        user_id: str,
        memory: Memory,
        reason: str = "",
    ):
        if self.persona_scheduler is None:
            return

        memory_type_val = memory.memory_type.value if hasattr(memory.memory_type, "value") else str(memory.memory_type)

        if not should_trigger_persona_update(memory_type_val, memory.importance):
            return

        await self.persona_scheduler.schedule_update(
            user_id=user_id,
            memory_id=memory.id,
            memory_type=memory_type_val,
            importance=memory.importance,
            reason=reason,
        )

    async def _create_memory_event(
        self,
        memory: Memory,
        event_type: MemoryEventType,
        event_reason: str
    ) -> MemoryEvent:
        """Create a memory lifecycle event."""
        event = MemoryEvent(
            id=str(uuid.uuid4()),
            memory_id=memory.id,
            event_type=event_type,
            event_metadata={"reason": event_reason}
        )
        return await self.memory_event_repository.create(event)
