from .interfaces import IMemoryClassifierService
from .llm_service import LLMService
from .prompt_service import PromptService
from ..schemas import MemoryClassificationResponse
from ..models import MemoryType, MemoryCategory


class MemoryClassifierService(IMemoryClassifierService):
    """Service to classify memories by type and category."""
    
    def __init__(self, llm_service: LLMService, prompt_service: PromptService):
        self.llm_service = llm_service
        self.prompt_service = prompt_service
    
    async def classify_memory(
        self,
        title: str,
        content: str
    ) -> tuple[MemoryType, MemoryCategory]:
        """Classify a memory into type and category."""
        # Load and format prompt
        prompt = self.prompt_service.format_prompt(
            "memory_classification",
            memory_title=title,
            memory_content=content
        )
        
        # Call LLM
        response_data = await self.llm_service.chat_json([
            {"role": "system", "content": prompt},
            {"role": "user", "content": "Classify this memory."}
        ])
        
        # Parse response
        classification_response = MemoryClassificationResponse(**response_data)
        
        # Convert to enums
        memory_type = MemoryType(classification_response.memory_type)
        category = MemoryCategory(classification_response.category)
        
        return memory_type, category
