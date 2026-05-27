
import logging
import asyncio
from typing import List, Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from .interfaces import (
    IContextBuilderService,
    IRetrievalService,
    IChatDomainService
)
from ..repositories.interfaces import (
    IPersonaProfileRepository,
    IMemoryRepository,
    ITaskRepository,
    ISummaryRepository
)
from ..models import (
    PersonaProfile,
    Memory,
    Task,
    TaskStatus,
    Summary,
    SummaryType,
    Message
)
from ..schemas import (
    BuiltContext,
    ContextPersona,
    ContextMemory,
    ContextWorkingMemory,
    ContextConversation,
    ContextDebugInfo
)
from ..mappers import DTOConverter
from ..core.tokenizer import get_tokenizer

logger = logging.getLogger(__name__)


class ContextBuilderService(IContextBuilderService):
    """Context builder service that assembles persona, memories, and conversation."""
    
    def __init__(
        self,
        persona_repo: IPersonaProfileRepository,
        memory_repo: IMemoryRepository,
        task_repo: ITaskRepository,
        summary_repo: ISummaryRepository,
        retrieval_service: IRetrievalService,
        chat_domain_service: IChatDomainService
    ):
        self.persona_repo = persona_repo
        self.memory_repo = memory_repo
        self.task_repo = task_repo
        self.summary_repo = summary_repo
        self.retrieval_service = retrieval_service
        self.chat_domain_service = chat_domain_service
        
        # Priority order for token allocation
        self.priority_order = [
            "current_input",
            "persona",
            "working_memory",
            "relevant_memories",
            "recent_conversation"
        ]
        
        # Default token budgets
        self.default_token_budgets = {
            "persona": 500,
            "working_memory": 300,
            "relevant_memories": 2000,
            "recent_conversation": 1000,
            "current_input": 200
        }
    
    async def build_context(
        self,
        user_id: str,
        current_input: str,
        conversation_id: Optional[str] = None,
        max_tokens: int = 4000,
        top_k_memories: int = 10
    ) -> BuiltContext:
        """Build complete context with token optimization."""
        logger.info(f"Building context for user {user_id}")
        
        # Step 1: Fetch all components in parallel
        persona, working_memory, relevant_memories, recent_conversation = await asyncio.gather(
            self._get_persona(user_id),
            self._get_working_memory(user_id),
            self._get_relevant_memories(user_id, current_input, top_k_memories),
            self._get_recent_conversation(conversation_id),
        )
        
        # Step 2: Assemble and optimize for token count
        return await self._assemble_and_optimize(
            user_id=user_id,
            current_input=current_input,
            persona=persona,
            working_memory=working_memory,
            relevant_memories=relevant_memories,
            recent_conversation=recent_conversation,
            max_tokens=max_tokens
        )
    
    def count_tokens(self, text: str) -> int:
        """Count tokens using tiktoken (supports Chinese + English mixed text)."""
        if not text:
            return 0
        return get_tokenizer().count_tokens(text)
    
    async def _get_persona(self, user_id: str) -> Optional[ContextPersona]:
        """Get user persona from profile."""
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
        """Get working memory (current task, project, goal)."""
        # Get active tasks
        active_tasks = await self.task_repo.get_by_user_id(user_id, TaskStatus.IN_PROGRESS)
        
        current_task = None
        current_project = None
        recent_context = None
        
        if active_tasks:
            current_task = active_tasks[0].title
            if active_tasks[0].description:
                recent_context = active_tasks[0].description
        
        # Get recent summary if available
        recent_summaries = await self.summary_repo.get_by_user_id(user_id, SummaryType.CONVERSATION)
        if recent_summaries:
            recent_summaries.sort(key=lambda s: s.created_at, reverse=True)
            if not recent_context and recent_summaries[0].content:
                recent_context = recent_summaries[0].content
        
        return ContextWorkingMemory(
            current_task=current_task,
            current_project=current_project,
            current_goal=None,
            recent_context=recent_context
        )
    
    async def _get_relevant_memories(
        self,
        user_id: str,
        query: str,
        top_k: int
    ) -> List[ContextMemory]:
        """Get relevant memories using semantic search."""
        try:
            search_result = await self.retrieval_service.retrieve_relevant_memories(
                user_id=user_id,
                query=query,
                top_k=top_k,
                include_scores=True
            )
            
            if not search_result.retrieved:
                return []
            
            # Batch fetch all memories instead of N+1 queries
            memory_ids = [r.id for r in search_result.retrieved]
            memories = await asyncio.gather(
                *[self.memory_repo.get_by_id(mid) for mid in memory_ids]
            )
            
            context_memories = [
                DTOConverter.to_context_memory(m)
                for m in memories
                if m is not None
            ]
            
            # Sort by importance (highest first)
            context_memories.sort(key=lambda m: m.importance, reverse=True)
            return context_memories
            
        except Exception as e:
            logger.warning(f"Failed to retrieve memories: {e}")
            return []
    
    async def _get_recent_conversation(
        self,
        conversation_id: Optional[str]
    ) -> List[ContextConversation]:
        """Get recent conversation history."""
        if not conversation_id:
            return []
        
        try:
            messages = await self.chat_domain_service.get_conversation_messages(conversation_id)
            
            # Convert to context conversation format
            context_messages = []
            for msg in messages[-20:]:  # Limit to last 20 messages initially
                context_messages.append(ContextConversation(
                    role=msg.role.value,
                    content=msg.content,
                    created_at=msg.created_at
                ))
            
            return context_messages
            
        except Exception as e:
            logger.warning(f"Failed to get conversation: {e}")
            return []
    
    async def _assemble_and_optimize(
        self,
        user_id: str,
        current_input: str,
        persona: Optional[ContextPersona],
        working_memory: ContextWorkingMemory,
        relevant_memories: List[ContextMemory],
        recent_conversation: List[ContextConversation],
        max_tokens: int
    ) -> BuiltContext:
        """Assemble all components and optimize for token count."""
        
        # Initialize debug info
        truncation_details = {}
        
        # Reserve tokens for current input (always keep)
        input_tokens = self.count_tokens(current_input)
        remaining_tokens = max_tokens - input_tokens
        
        # Process components in priority order
        # 1. Persona
        persona_text = self._format_persona(persona)
        persona_tokens = self.count_tokens(persona_text)
        if persona_tokens > remaining_tokens * 0.3:
            # Compress persona
            persona_text = self._compress_persona(persona, max_tokens=int(remaining_tokens * 0.3))
            persona_tokens = self.count_tokens(persona_text)
            truncation_details["persona"] = "compressed"
        remaining_tokens -= persona_tokens
        
        # 2. Working memory
        working_memory_text = self._format_working_memory(working_memory)
        working_memory_tokens = self.count_tokens(working_memory_text)
        if working_memory_tokens > remaining_tokens * 0.15:
            working_memory_text = self._compress_working_memory(working_memory, max_tokens=int(remaining_tokens * 0.15))
            working_memory_tokens = self.count_tokens(working_memory_text)
            truncation_details["working_memory"] = "compressed"
        remaining_tokens -= working_memory_tokens
        
        # 3. Relevant memories (priority: importance > recency)
        memories_text, included_memories, memories_tokens = self._format_and_select_memories(
            relevant_memories,
            budget_tokens=int(remaining_tokens * 0.6)
        )
        remaining_tokens -= memories_tokens
        if len(included_memories) < len(relevant_memories):
            truncation_details["memories_included"] = f"{len(included_memories)}/{len(relevant_memories)}"
        
        # 4. Recent conversation (use remaining tokens)
        conversation_text, included_conversation, conversation_tokens = self._format_and_select_conversation(
            recent_conversation,
            budget_tokens=remaining_tokens
        )
        if len(included_conversation) < len(recent_conversation):
            truncation_details["conversation_included"] = f"{len(included_conversation)}/{len(recent_conversation)}"
        
        # Assemble final text
        assembled_text = self._assemble_final_text(
            persona_text=persona_text,
            working_memory_text=working_memory_text,
            memories_text=memories_text,
            conversation_text=conversation_text,
            current_input=current_input
        )
        
        total_tokens = self.count_tokens(assembled_text)
        
        # Create debug info
        debug_info = ContextDebugInfo(
            total_tokens=total_tokens,
            persona_tokens=persona_tokens,
            memories_tokens=memories_tokens,
            working_memory_tokens=working_memory_tokens,
            conversation_tokens=conversation_tokens,
            num_memories=len(included_memories),
            num_conversation_messages=len(included_conversation),
            truncation_details=truncation_details,
            priority_order=self.priority_order
        )
        
        return BuiltContext(
            persona=persona,
            relevant_memories=included_memories,
            working_memory=working_memory,
            recent_conversation=included_conversation,
            current_input=current_input,
            debug_info=debug_info,
            assembled_text=assembled_text
        )
    
    def _format_persona(self, persona: Optional[ContextPersona]) -> str:
        """Format persona to text."""
        if not persona:
            return ""
        
        parts = ["[USER PERSONA]"]
        if persona.name:
            parts.append(f"Name: {persona.name}")
        if persona.bio:
            parts.append(f"Bio: {persona.bio}")
        if persona.preferences:
            parts.append(f"Preferences: {self._dict_to_string(persona.preferences)}")
        if persona.skills:
            parts.append(f"Skills: {', '.join(persona.skills)}")
        if persona.goals:
            parts.append(f"Goals: {'; '.join(persona.goals)}")
        if persona.communication_style:
            parts.append(f"Communication Style: {persona.communication_style}")
        if persona.work_style:
            parts.append(f"Work Style: {persona.work_style}")
        
        return "\n".join(parts) + "\n\n"
    
    def _compress_persona(self, persona: Optional[ContextPersona], max_tokens: int) -> str:
        """Compress persona to fit within token budget using token-based truncation."""
        if not persona:
            return ""
        
        # Priority: name, bio, key preferences
        parts = ["[USER PERSONA]"]
        if persona.name:
            parts.append(f"Name: {persona.name}")
        if persona.bio:
            tokenizer = get_tokenizer()
            bio_text = persona.bio
            bio_tokens = self.count_tokens(bio_text)
            if bio_tokens > max_tokens // 3:
                bio_text = tokenizer.truncate(bio_text, max_tokens // 3)
            parts.append(f"Bio: {bio_text}")
        if persona.preferences:
            keys = list(persona.preferences.keys())[:3]
            pref_str = ", ".join(f"{k}: {persona.preferences[k]}" for k in keys)
            parts.append(f"Preferences: {pref_str}")
        
        result = "\n".join(parts) + "\n\n"
        
        # Ensure fits
        while self.count_tokens(result) > max_tokens and len(parts) > 1:
            parts.pop()
            result = "\n".join(parts) + "\n\n"
        
        return result
    
    def _format_working_memory(self, working_memory: ContextWorkingMemory) -> str:
        """Format working memory to text."""
        parts = ["[WORKING MEMORY]"]
        has_content = False
        
        if working_memory.current_task:
            parts.append(f"Current Task: {working_memory.current_task}")
            has_content = True
        if working_memory.current_project:
            parts.append(f"Current Project: {working_memory.current_project}")
            has_content = True
        if working_memory.current_goal:
            parts.append(f"Current Goal: {working_memory.current_goal}")
            has_content = True
        if working_memory.recent_context:
            parts.append(f"Recent Context: {working_memory.recent_context}")
            has_content = True
        
        if not has_content:
            return ""
        
        return "\n".join(parts) + "\n\n"
    
    def _compress_working_memory(self, working_memory: ContextWorkingMemory, max_tokens: int) -> str:
        """Compress working memory using token-based truncation."""
        parts = ["[WORKING MEMORY]"]
        if working_memory.current_task:
            parts.append(f"Task: {working_memory.current_task}")
        if working_memory.recent_context:
            tokenizer = get_tokenizer()
            ctx_text = working_memory.recent_context
            ctx_tokens = self.count_tokens(ctx_text)
            if ctx_tokens > max_tokens // 2:
                ctx_text = tokenizer.truncate(ctx_text, max_tokens // 2)
            parts.append(f"Context: {ctx_text}")

        result = "\n".join(parts) + "\n\n"

        while self.count_tokens(result) > max_tokens and len(parts) > 1:
            parts.pop()
            result = "\n".join(parts) + "\n\n"

        return result
    
    def _format_and_select_memories(
        self,
        memories: List[ContextMemory],
        budget_tokens: int
    ) -> tuple[str, List[ContextMemory], int]:
        """Format memories and select those that fit in budget."""
        parts = []
        included = []
        total_tokens = 0
        
        if not memories:
            return "", [], 0
        
        parts.append("[RELEVANT MEMORIES]")
        
        tokenizer = get_tokenizer()
        for memory in memories:
            memory_parts = []
            title = memory.title or f"Memory {memory.id}"
            memory_parts.append(f"- {title}")
            memory_parts.append(f"  Type: {memory.memory_type.value}")
            memory_parts.append(f"  Importance: {memory.importance:.2f}")
            content = memory.content
            if self.count_tokens(content) > 80:
                content = tokenizer.truncate(content, 80)
            memory_parts.append(f"  Content: {content}")
            memory_text = "\n".join(memory_parts)
            
            memory_tokens = self.count_tokens(memory_text + "\n")
            
            if total_tokens + memory_tokens <= budget_tokens:
                parts.append(memory_text)
                included.append(memory)
                total_tokens += memory_tokens
            else:
                continue
        
        if len(parts) > 1:
            return "\n".join(parts) + "\n\n", included, total_tokens
        return "", [], 0
    
    def _format_and_select_conversation(
        self,
        conversation: List[ContextConversation],
        budget_tokens: int
    ) -> tuple[str, List[ContextConversation], int]:
        """Format conversation, keeping most recent messages that fit."""
        if not conversation:
            return "", [], 0
        
        parts = ["[RECENT CONVERSATION]"]
        included = []
        total_tokens = 0
        
        # Iterate from most recent backwards
        for msg in reversed(conversation):
            msg_text = f"{msg.role}: {msg.content}"
            msg_tokens = self.count_tokens(msg_text + "\n")
            
            if total_tokens + msg_tokens <= budget_tokens:
                parts.insert(1, msg_text)  # Insert after header
                included.insert(0, msg)
                total_tokens += msg_tokens
            else:
                continue
        
        if len(parts) > 1:
            return "\n".join(parts) + "\n\n", included, total_tokens
        return "", [], 0
    
    def _assemble_final_text(
        self,
        persona_text: str,
        working_memory_text: str,
        memories_text: str,
        conversation_text: str,
        current_input: str
    ) -> str:
        """Assemble final context text."""
        parts = []
        
        if persona_text:
            parts.append(persona_text)
        if working_memory_text:
            parts.append(working_memory_text)
        if memories_text:
            parts.append(memories_text)
        if conversation_text:
            parts.append(conversation_text)
        
        parts.append(f"[CURRENT USER INPUT]\n{current_input}")
        
        return "\n".join(parts)
    
    def _dict_to_string(self, d: Dict[str, Any]) -> str:
        """Convert dict to readable string."""
        return ", ".join(f"{k}: {v}" for k, v in d.items())

