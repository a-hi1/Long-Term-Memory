from typing import List, Dict
from ..models import Message
from .interfaces import IMemoryExtractorService
from .llm_service import LLMService
from .prompt_service import PromptService
from ..schemas import ExtractedMemoryCandidate, MemoryExtractionResponse


class MemoryExtractorService(IMemoryExtractorService):
    """Service to extract valuable memories from conversations."""
    
    def __init__(self, llm_service: LLMService, prompt_service: PromptService):
        self.llm_service = llm_service
        self.prompt_service = prompt_service
    
    async def extract_memories(
        self,
        conversation_history: List[Message],
        latest_message: str
    ) -> List[ExtractedMemoryCandidate]:
        """Extract valuable memories from conversation."""
        # Format conversation history
        conversation_text = self._format_conversation_history(conversation_history)
        
        # Load and format prompt
        prompt = self.prompt_service.format_prompt(
            "memory_extraction",
            conversation_history=conversation_text,
            latest_message=latest_message
        )
        
        # Call LLM
        response_data = await self.llm_service.chat_json([
            {"role": "system", "content": prompt},
            {"role": "user", "content": "Extract memories from this conversation."}
        ])
        
        # Parse response
        extraction_response = MemoryExtractionResponse(**response_data)
        
        # Filter candidates that should be extracted
        valid_candidates = [
            candidate for candidate in extraction_response.memories 
            if candidate.should_extract
        ]
        
        return valid_candidates
    
    def _format_conversation_history(self, messages: List[Message]) -> str:
        """Format messages into readable conversation text."""
        lines = []
        for msg in messages:
            role = "User" if msg.role == "user" else "Assistant"
            lines.append(f"{role}: {msg.content}")
        return "\n".join(lines)
