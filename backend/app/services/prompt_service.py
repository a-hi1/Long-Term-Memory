import os
from typing import Dict
from pathlib import Path


class PromptService:
    """Service to load and manage prompts from files."""
    
    def __init__(self, prompts_dir: str = None):
        if prompts_dir is None:
            # Default to prompts directory relative to this file
            prompts_dir = Path(__file__).parent / ".." / "prompts"
        self.prompts_dir = Path(prompts_dir)
        self._prompt_cache: Dict[str, str] = {}
    
    def load_prompt(self, prompt_name: str) -> str:
        """Load a prompt from a .txt file."""
        if prompt_name in self._prompt_cache:
            return self._prompt_cache[prompt_name]
        
        prompt_path = self.prompts_dir / f"{prompt_name}.txt"
        if not prompt_path.exists():
            raise FileNotFoundError(f"Prompt file not found: {prompt_path}")
        
        with open(prompt_path, "r", encoding="utf-8") as f:
            prompt_content = f.read()
        
        self._prompt_cache[prompt_name] = prompt_content
        return prompt_content
    
    def format_prompt(self, prompt_name: str, **kwargs) -> str:
        """Load and format a prompt with variables."""
        prompt = self.load_prompt(prompt_name)
        for key, value in kwargs.items():
            prompt = prompt.replace(f"{{{{{key}}}}}", str(value))
        return prompt
