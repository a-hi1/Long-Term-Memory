
import asyncio
import logging
from typing import Dict, List, Any, Callable, Optional
from enum import Enum
from dataclasses import dataclass
from datetime import datetime, timezone
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor


logger = logging.getLogger(__name__)


class MemoryEventType(Enum):
    """Types of memory events."""
    MEMORY_CREATED = "memory_created"
    MEMORY_UPDATED = "memory_updated"
    MEMORY_DELETED = "memory_deleted"
    MEMORY_ACCESSED = "memory_accessed"
    MEMORY_ARCHIVED = "memory_archived"
    MEMORY_RESTORED = "memory_restored"
    CONVERSATION_ENDED = "conversation_ended"
    TRIGGER_EXTRACTION = "trigger_extraction"
    PERSONA_UPDATED = "persona_updated"
    RERANK_REQUESTED = "rerank_requested"


@dataclass
class MemoryEvent:
    """Memory event data structure."""
    event_id: str
    event_type: MemoryEventType
    user_id: str
    timestamp: datetime
    payload: Dict[str, Any]
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class EventBus:
    """Simple in-memory event bus for memory events."""
    
    def __init__(self):
        self._handlers: Dict[MemoryEventType, List[Callable]] = defaultdict(list)
        self._all_handlers: List[Callable] = []
        self._executor = ThreadPoolExecutor(max_workers=4)
        self._event_queue: asyncio.Queue = None
        self._running = False
    
    def subscribe(
        self,
        event_type: Optional[MemoryEventType],
        handler: Callable
    ):
        """Subscribe a handler to an event type."""
        if event_type is None:
            self._all_handlers.append(handler)
        else:
            self._handlers[event_type].append(handler)
        
        logger.debug(f"Subscribed handler to {event_type or 'all events'}")
    
    def unsubscribe(
        self,
        event_type: Optional[MemoryEventType],
        handler: Callable
    ):
        """Unsubscribe a handler."""
        if event_type is None:
            if handler in self._all_handlers:
                self._all_handlers.remove(handler)
        else:
            if handler in self._handlers[event_type]:
                self._handlers[event_type].remove(handler)
    
    async def publish(self, event: MemoryEvent):
        """Publish an event to all subscribers."""
        logger.debug(f"Publishing event: {event.event_type} for user {event.user_id}")
        
        # Collect all handlers
        handlers = list(self._all_handlers)
        if event.event_type in self._handlers:
            handlers.extend(self._handlers[event.event_type])
        
        # Execute handlers
        tasks = []
        for handler in handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    task = asyncio.create_task(handler(event))
                    tasks.append(task)
                else:
                    self._executor.submit(handler, event)
            except Exception as e:
                logger.exception(f"Handler failed: {e}")
        
        # Wait for async handlers
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
    
    async def start(self):
        """Start the event bus."""
        self._running = True
        self._event_queue = asyncio.Queue()
        logger.info("Event bus started")
    
    async def stop(self):
        """Stop the event bus."""
        self._running = False
        self._executor.shutdown(wait=False)
        logger.info("Event bus stopped")


class MemoryPipeline:
    """
    Event-driven memory processing pipeline.
    
    Handles:
    - Memory extraction
    - Deduplication
    - Quality control
    - Persona updates
    """
    
    def __init__(
        self,
        event_bus: EventBus,
        # We'll inject services later, keeping this decoupled
    ):
        self.event_bus = event_bus
        self._register_handlers()
        logger.info("MemoryPipeline initialized")
    
    def _register_handlers(self):
        """Register event handlers."""
        self.event_bus.subscribe(
            MemoryEventType.CONVERSATION_ENDED,
            self._handle_conversation_ended
        )
        self.event_bus.subscribe(
            MemoryEventType.MEMORY_CREATED,
            self._handle_memory_created
        )
        self.event_bus.subscribe(
            MemoryEventType.TRIGGER_EXTRACTION,
            self._handle_trigger_extraction
        )
    
    async def _handle_conversation_ended(self, event: MemoryEvent):
        """Handle conversation ended event."""
        logger.info(f"Conversation ended for user {event.user_id}")
        
        conversation_id = event.payload.get("conversation_id")
        
        if conversation_id:
            extraction_event = MemoryEvent(
                event_id=f"extract_{conversation_id}",
                event_type=MemoryEventType.TRIGGER_EXTRACTION,
                user_id=event.user_id,
                timestamp=datetime.now(timezone.utc),
                payload={
                    "conversation_id": conversation_id,
                    "force": event.payload.get("force", False)
                }
            )
            await self.event_bus.publish(extraction_event)
    
    async def _handle_memory_created(self, event: MemoryEvent):
        """Handle memory created event."""
        memory_id = event.payload.get("memory_id")
        
        if memory_id:
            logger.debug(f"Memory {memory_id} created, post-processing...")
    
    async def _handle_trigger_extraction(self, event: MemoryEvent):
        """Trigger memory extraction process."""
        logger.info(f"Memory extraction triggered for user {event.user_id}")
        
        # This would call the extraction service
        # For now, just log
        logger.debug(f"Extraction params: {event.payload}")
    
    async def request_extraction(
        self,
        user_id: str,
        conversation_id: Optional[str] = None,
        force: bool = False
    ):
        """Request memory extraction."""
        event = MemoryEvent(
            event_id=f"req_{int(datetime.now(timezone.utc).timestamp())}",
            event_type=MemoryEventType.TRIGGER_EXTRACTION,
            user_id=user_id,
            timestamp=datetime.now(timezone.utc),
            payload={
                "conversation_id": conversation_id,
                "force": force
            }
        )
        await self.event_bus.publish(event)


# Global instances (would use DI in production)
_event_bus = EventBus()
_memory_pipeline = MemoryPipeline(_event_bus)


def get_event_bus() -> EventBus:
    """Get the global event bus."""
    return _event_bus


def get_memory_pipeline() -> MemoryPipeline:
    """Get the global memory pipeline."""
    return _memory_pipeline
