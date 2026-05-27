import tiktoken
from functools import lru_cache
from typing import List
from ..config import get_settings
from .logging import get_logger

logger = get_logger(__name__)


class Tokenizer:
    """Tokenizer using tiktoken for accurate token counting."""
    
    def __init__(self, model_name: str = "gpt-4o"):
        """
        Initialize tokenizer with model name.
        Common options: "gpt-4o", "gpt-3.5-turbo", "cl100k_base" (通用）
        """
        try:
            self.encoder = tiktoken.encoding_for_model(model_name)
        except KeyError:
            logger.warning(f"Model {model_name} not found, using cl100k_base")
            self.encoder = tiktoken.get_encoding("cl100k_base")
        
        self.settings = get_settings()
        logger.info(f"Tokenizer initialized with model: {model_name}")
    
    def count_tokens(self, text: str) -> int:
        """Count tokens in text accurately."""
        if not text:
            return 0
        return len(self.encoder.encode(text))
    
    def count_tokens_batch(self, texts: List[str]) -> List[int]:
        """Count tokens for multiple texts."""
        return [self.count_tokens(text) for text in texts]
    
    def truncate(self, text: str, max_tokens: int, from_end: bool = False) -> str:
        """
        Truncate text to fit within max_tokens.
        
        Args:
            text: Text to truncate
            max_tokens: Maximum tokens allowed
            from_end: Whether to truncate from the end (keep start)
                     or from the start (keep end)
        """
        tokens = self.encoder.encode(text)
        
        if len(tokens) <= max_tokens:
            return text
        
        if from_end:
            # Keep the beginning, truncate the end
            truncated = tokens[:max_tokens]
        else:
            # Keep the end, truncate the beginning
            truncated = tokens[-max_tokens:]
        
        return self.encoder.decode(truncated)
    
    def split_by_tokens(self, text: str, chunk_size: int, overlap: int = 0) -> List[str]:
        """
        Split text into chunks of max_tokens size with optional overlap.
        """
        tokens = self.encoder.encode(text)
        chunks = []
        
        start = 0
        while start < len(tokens):
            end = min(start + chunk_size, len(tokens))
            chunk = tokens[start:end]
            chunks.append(self.encoder.decode(chunk))
            start = end - overlap
        
        return chunks


# Global tokenizer instance
_tokenizer_instance: Tokenizer | None = None


def get_tokenizer() -> Tokenizer:
    """Get or create global tokenizer instance."""
    global _tokenizer_instance
    if _tokenizer_instance is None:
        _tokenizer_instance = Tokenizer()
    return _tokenizer_instance
