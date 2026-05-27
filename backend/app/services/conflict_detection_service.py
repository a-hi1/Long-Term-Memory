from typing import List
from .interfaces import IConflictDetectionService
from .llm_service import LLMService
from .prompt_service import PromptService
from ..schemas import MemoryConflictResponse
from ..models import Memory, MemoryType, MemoryCategory


class ConflictDetectionService(IConflictDetectionService):
    """Service to detect and resolve memory conflicts."""
    
    def __init__(self, llm_service: LLMService, prompt_service: PromptService):
        self.llm_service = llm_service
        self.prompt_service = prompt_service
    
    async def detect_conflicts(
        self,
        new_title: str,
        new_content: str,
        new_type: MemoryType,
        new_category: MemoryCategory,
        existing_memories: List[Memory]
    ) -> MemoryConflictResponse:
        """Detect conflicts with existing memories."""
        # If no existing memories, no conflict
        if not existing_memories:
            return MemoryConflictResponse(
                has_conflict=False,
                conflicting_memory_id=None,
                conflict_type="NONE",
                resolution_action="KEEP_BOTH",
                reasoning="No existing memories to conflict with."
            )
        
        # Format existing memories for prompt
        existing_memories_text = self._format_existing_memories(existing_memories)
        
        # Load and format prompt
        prompt = self.prompt_service.format_prompt(
            "conflict_detection",
            new_title=new_title,
            new_content=new_content,
            new_type=new_type.value,
            new_category=new_category.value,
            existing_memories=existing_memories_text
        )
        
        # Call LLM
        response_data = await self.llm_service.chat_json([
            {"role": "system", "content": prompt},
            {"role": "user", "content": "Detect conflicts with existing memories."}
        ])
        
        # Parse response
        return MemoryConflictResponse(**response_data)
    
    def _format_existing_memories(self, memories: List[Memory]) -> str:
        """Format existing memories for the prompt."""
        lines = []
        for memory in memories:
            lines.append(
                f"ID: {memory.id}\n"
                f"Title: {memory.title}\n"
                f"Content: {memory.content}\n"
                f"Type: {memory.memory_type.value}\n"
                f"Category: {memory.category.value}\n"
                f"---"
            )
        return "\n".join(lines)
