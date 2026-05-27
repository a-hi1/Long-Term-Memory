from .interfaces import IImportanceScoringService
from .llm_service import LLMService
from .prompt_service import PromptService
from ..schemas import MemoryImportanceResponse
from ..models import MemoryType, MemoryCategory


class ImportanceScoringService(IImportanceScoringService):
    """Service to score memory importance and confidence."""
    
    def __init__(self, llm_service: LLMService, prompt_service: PromptService):
        self.llm_service = llm_service
        self.prompt_service = prompt_service
    
    async def score_importance(
        self,
        title: str,
        content: str,
        memory_type: MemoryType,
        category: MemoryCategory
    ) -> tuple[float, float]:
        """
        Score memory importance and confidence.
        Returns: (importance_score, confidence_score)
        """
        # Load and format prompt
        prompt = self.prompt_service.format_prompt(
            "importance_scoring",
            memory_type=memory_type.value,
            memory_category=category.value,
            memory_title=title,
            memory_content=content
        )
        
        # Call LLM
        response_data = await self.llm_service.chat_json([
            {"role": "system", "content": prompt},
            {"role": "user", "content": "Score this memory's importance."}
        ])
        
        # Parse response
        scoring_response = MemoryImportanceResponse(**response_data)
        
        # Clamp values to valid range (0.0-1.0)
        importance = max(0.0, min(1.0, scoring_response.importance_score))
        confidence = max(0.0, min(1.0, scoring_response.confidence_score))
        
        return importance, confidence
