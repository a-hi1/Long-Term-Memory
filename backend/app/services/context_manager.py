
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import logging
from .interfaces import IContextBuilderService, IRetrievalService
from ..repositories.interfaces import IPersonaProfileRepository, IMemoryRepository
from ..models import PersonaProfile, Memory, Message
from ..schemas import BuiltContext, ContextMemory, ContextPersona, ContextWorkingMemory
from ..mappers import DTOConverter
from ..core.tokenizer import get_tokenizer, Tokenizer


logger = logging.getLogger(__name__)


class ContextElementType(Enum):
    PERSONA = "persona"
    WORKING_MEMORY = "working_memory"
    RETRIEVED_MEMORY = "retrieved_memory"
    RECENT_CONVERSATION = "recent_conversation"
    CURRENT_INPUT = "current_input"


@dataclass
class ContextElement:
    """Represents a single element in context with token budget."""
    type: ContextElementType
    content: str
    priority: int  # Higher = more important
    tokens: int
    metadata: Dict[str, Any] = None
    id: Optional[str] = None


class ContextBudgetManager:
    """
    Professional context window management.
    Ensures we never exceed token limit while maximizing utility.
    """
    
    def __init__(self, max_tokens: int, tokenizer: Tokenizer):
        self.max_tokens = max_tokens
        self.tokenizer = tokenizer
        self.reserved_tokens = 0
        self.used_tokens = 0
        self.elements: List[ContextElement] = []
        
        # Default priority weights (10 = highest)
        self.priority_weights = {
            ContextElementType.CURRENT_INPUT: 10,
            ContextElementType.PERSONA: 9,
            ContextElementType.WORKING_MEMORY: 8,
            ContextElementType.RETRIEVED_MEMORY: 7,
            ContextElementType.RECENT_CONVERSATION: 6,
        }
        
        # Token allocation ratios
        self.allocation_ratios = {
            ContextElementType.CURRENT_INPUT: 0.15,  # 15%
            ContextElementType.PERSONA: 0.20,         # 20%
            ContextElementType.WORKING_MEMORY: 0.10,  # 10%
            ContextElementType.RETRIEVED_MEMORY: 0.40, # 40%
            ContextElementType.RECENT_CONVERSATION: 0.15, # 15%
        }
    
    def get_allocated_budget(self, element_type: ContextElementType) -> int:
        """Get token budget for an element type."""
        available = self.max_tokens - self.reserved_tokens
        return int(available * self.allocation_ratios.get(element_type, 0.1))
    
    def add_element(self, element: ContextElement) -> bool:
        """Try to add an element to context, respecting budget."""
        budget = self.get_allocated_budget(element.type)
        
        # Check if element fits
        if self.used_tokens + element.tokens <= self.max_tokens:
            self.elements.append(element)
            self.used_tokens += element.tokens
            return True
        
        # Try to truncate
        if element.tokens > budget:
            # Truncate to fit within budget
            truncated_content = self.tokenizer.truncate(
                element.content, 
                budget, 
                from_end=True
            )
            element.content = truncated_content
            element.tokens = self.tokenizer.count_tokens(truncated_content)
            
            if self.used_tokens + element.tokens <= self.max_tokens:
                self.elements.append(element)
                self.used_tokens += element.tokens
                return True
        
        return False
    
    def optimize_context(self) -> List[ContextElement]:
        """
        Optimize context by:
        1. Sorting by priority
        2. Truncating lower priority elements
        3. Ensuring we stay under max tokens
        """
        # Sort by priority
        self.elements.sort(key=lambda e: e.priority, reverse=True)
        
        optimized = []
        total_tokens = 0
        
        for element in self.elements:
            if total_tokens + element.tokens <= self.max_tokens:
                optimized.append(element)
                total_tokens += element.tokens
            else:
                # Try to fit by truncating
                remaining = self.max_tokens - total_tokens
                if remaining > 50:  # At least 50 tokens worth adding
                    truncated = self.tokenizer.truncate(element.content, remaining, from_end=True)
                    new_elem = ContextElement(
                        type=element.type,
                        content=truncated,
                        priority=element.priority,
                        tokens=self.tokenizer.count_tokens(truncated),
                        metadata=element.metadata,
                        id=element.id
                    )
                    optimized.append(new_elem)
                    total_tokens += new_elem.tokens
        
        return optimized


class MemoryDeduplicator:
    """
    Deduplicate and merge similar memories.
    Uses semantic similarity + metadata matching.
    """
    
    def __init__(self, tokenizer: Tokenizer, similarity_threshold: float = 0.85):
        self.tokenizer = tokenizer
        self.similarity_threshold = similarity_threshold
    
    def calculate_similarity(self, content1: str, content2: str) -> float:
        """
        Calculate simple semantic similarity using token overlap.
        (Production would use actual embeddings)
        """
        tokens1 = set(self.tokenizer.encoder.encode(content1))
        tokens2 = set(self.tokenizer.encoder.encode(content2))
        
        if not tokens1 or not tokens2:
            return 0.0
        
        intersection = tokens1.intersection(tokens2)
        union = tokens1.union(tokens2)
        
        return len(intersection) / len(union)
    
    def deduplicate(self, memories: List[ContextMemory]) -> Tuple[List[ContextMemory], List[str]]:
        """
        Deduplicate memories and return:
        - Deduplicated memories
        - IDs of removed (merged) memories
        """
        if len(memories) <= 1:
            return memories, []
        
        kept: List[ContextMemory] = []
        removed_ids: List[str] = []
        
        # Sort by importance
        sorted_memories = sorted(memories, key=lambda m: m.importance, reverse=True)
        
        for memory in sorted_memories:
            # Check if similar to any kept memory
            is_duplicate = False
            
            for kept_memory in kept:
                similarity = self.calculate_similarity(
                    memory.content, 
                    kept_memory.content
                )
                
                # Also check type/category
                same_type = memory.memory_type == kept_memory.memory_type
                
                if similarity > self.similarity_threshold and same_type:
                    # This is a duplicate, merge or skip
                    is_duplicate = True
                    removed_ids.append(memory.id)
                    
                    # Update kept memory's metadata (combine)
                    kept_memory.importance = max(
                        kept_memory.importance, 
                        memory.importance
                    )
                    break
            
            if not is_duplicate:
                kept.append(memory)
        
        return kept, removed_ids
    
    def merge_memories(self, memories: List[ContextMemory]) -> Optional[ContextMemory]:
        """
        Merge multiple related memories into a single consolidated memory.
        """
        if not memories:
            return None
        
        if len(memories) == 1:
            return memories[0]
        
        # Sort by importance
        memories.sort(key=lambda m: m.importance, reverse=True)
        
        # Take the most important as base
        base = memories[0]
        
        # Combine contents
        combined_content = [f"1. {base.content}"]
        for i, mem in enumerate(memories[1:], 2):
            combined_content.append(f"{i}. {mem.content}")
        
        merged_content = "\n".join(combined_content)
        
        # Create merged memory
        merged = ContextMemory(
            id=base.id,
            content=merged_content,
            memory_type=base.memory_type,
            importance=max(m.importance for m in memories),
            confidence=max(m.confidence for m in memories),
            created_at=min(m.created_at for m in memories),
        )
        
        return merged


class ContextBuilderServiceV2(IContextBuilderService):
    """
    Enhanced Context Builder with professional token management.
    """
    
    def __init__(
        self,
        persona_repo: IPersonaProfileRepository,
        memory_repo: IMemoryRepository,
        retrieval_service: IRetrievalService
    ):
        self.persona_repo = persona_repo
        self.memory_repo = memory_repo
        self.retrieval_service = retrieval_service
        self.tokenizer = get_tokenizer()
        self.deduplicator = MemoryDeduplicator(self.tokenizer)
        
        logger.info("ContextBuilderServiceV2 initialized with professional token management")
    
    async def build_context(
        self,
        user_id: str,
        current_input: str,
        conversation_id: Optional[str] = None,
        max_tokens: int = 4096,
        top_k_memories: int = 15,
    ) -> BuiltContext:
        """
        Build context with professional window management.
        """
        logger.info(f"Building context for user {user_id}, max_tokens={max_tokens}")
        
        # Initialize budget manager
        budget_manager = ContextBudgetManager(max_tokens, self.tokenizer)
        
        # 1. Get components
        persona = await self._get_persona(user_id)
        working_memory = await self._get_working_memory(user_id)
        retrieved_memories = await self._get_retrieved_memories(user_id, current_input, top_k_memories)
        
        # 2. Deduplicate memories
        deduplicated, removed_ids = self.deduplicator.deduplicate(retrieved_memories)
        
        if removed_ids:
            logger.info(f"Deduplicated {len(removed_ids)} memories")
        
        # 3. Build elements
        elements = self._build_context_elements(
            current_input,
            persona,
            working_memory,
            deduplicated
        )
        
        # 4. Add to budget manager
        for elem in elements:
            budget_manager.add_element(elem)
        
        # 5. Optimize
        optimized = budget_manager.optimize_context()
        
        # 6. Assemble final context
        final_context = self._assemble_from_elements(optimized)
        
        logger.info(f"Context built, final tokens={budget_manager.used_tokens}")
        
        return BuiltContext(
            persona=persona,
            relevant_memories=deduplicated,
            working_memory=working_memory,
            recent_conversation=[],
            current_input=current_input,
            assembled_text=final_context
        )
    
    def _build_context_elements(
        self,
        current_input: str,
        persona: Optional[ContextPersona],
        working_memory: ContextWorkingMemory,
        memories: List[ContextMemory]
    ) -> List[ContextElement]:
        """Build context elements from components."""
        elements: List[ContextElement] = []
        
        # Current input (highest priority)
        if current_input:
            elements.append(ContextElement(
                type=ContextElementType.CURRENT_INPUT,
                content=f"[CURRENT USER INPUT]\n{current_input}",
                priority=10,
                tokens=self.tokenizer.count_tokens(current_input)
            ))
        
        # Persona
        if persona:
            persona_text = self._format_persona(persona)
            elements.append(ContextElement(
                type=ContextElementType.PERSONA,
                content=persona_text,
                priority=9,
                tokens=self.tokenizer.count_tokens(persona_text)
            ))
        
        # Working Memory
        if working_memory:
            wm_text = self._format_working_memory(working_memory)
            if wm_text:
                elements.append(ContextElement(
                    type=ContextElementType.WORKING_MEMORY,
                    content=wm_text,
                    priority=8,
                    tokens=self.tokenizer.count_tokens(wm_text)
                ))
        
        # Retrieved memories (each is a separate element)
        for i, memory in enumerate(memories):
            memory_text = self._format_memory(memory)
            elements.append(ContextElement(
                type=ContextElementType.RETRIEVED_MEMORY,
                content=memory_text,
                priority=7 - (i // 3),  # Gradual priority drop
                tokens=self.tokenizer.count_tokens(memory_text),
                id=memory.id
            ))
        
        return elements
    
    async def _get_persona(self, user_id: str) -> Optional[ContextPersona]:
        """Get user persona."""
        profile = await self.persona_repo.get_by_user_id(user_id)
        if not profile:
            return None
        
        return ContextPersona(
            user_id=user_id,
            name=profile.name,
            bio=profile.bio,
            preferences=profile.preferences,
            skills=profile.skills,
            goals=profile.goals,
            communication_style=profile.communication_style,
            work_style=profile.work_style
        )
    
    async def _get_working_memory(self, user_id: str) -> ContextWorkingMemory:
        """Get working memory (current focus)."""
        return ContextWorkingMemory(
            current_task=None,
            current_project=None,
            current_goal=None,
            recent_context=None
        )
    
    async def _get_retrieved_memories(
        self,
        user_id: str,
        query: str,
        top_k: int
    ) -> List[ContextMemory]:
        """Get and rerank memories."""
        try:
            search_result = await self.retrieval_service.retrieve_relevant_memories(
                user_id=user_id,
                query=query,
                top_k=top_k
            )
            
            context_memories = []
            for retrieved in search_result.retrieved:
                memory = await self.memory_repo.get_by_id(retrieved.id)
                if memory:
                    context_memories.append(DTOConverter.to_context_memory(memory))
            
            return context_memories
            
        except Exception as e:
            logger.warning(f"Failed to retrieve memories: {e}")
            return []
    
    def _format_persona(self, persona: ContextPersona) -> str:
        """Format persona in concise way."""
        parts = ["[USER PROFILE]"]
        if persona.name:
            parts.append(f"Name: {persona.name}")
        if persona.bio:
            parts.append(f"About: {persona.bio}")
        if persona.preferences:
            parts.append(f"Preferences: {self._dict_to_text(persona.preferences)}")
        
        return "\n".join(parts) + "\n"
    
    def _format_working_memory(self, wm: ContextWorkingMemory) -> str:
        """Format working memory."""
        parts = []
        if wm.current_task:
            parts.append(f"[CURRENT TASK]\n{wm.current_task}")
        if wm.recent_context:
            parts.append(f"[RECENT CONTEXT]\n{wm.recent_context}")
        
        return "\n".join(parts) if parts else ""
    
    def _format_memory(self, memory: ContextMemory) -> str:
        """Format a single memory."""
        title = memory.title or "Memory"
        return f"[{title}] ({memory.memory_type.value}, Importance: {memory.importance:.2f})\n{memory.content}"
    
    def _assemble_from_elements(self, elements: List[ContextElement]) -> str:
        """Assemble final context from elements."""
        return "\n".join(elem.content for elem in elements)
    
    def _dict_to_text(self, d: Dict) -> str:
        """Convert dict to readable text."""
        if not d:
            return ""
        return "; ".join(f"{k}: {v}" for k, v in d.items())
