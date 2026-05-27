
import time
import logging
from typing import List, Tuple, Dict
from datetime import datetime, timezone
from dataclasses import dataclass
from enum import Enum
from .interfaces import IRetrievalService, ILLMService
from ..repositories.interfaces import IMemoryRepository
from ..models import Memory, MemoryStatus
from ..schemas import RetrievedMemory, RetrievedMemoryScore, MemorySearchResponse
from ..mappers import DTOConverter
from ..core.tokenizer import get_tokenizer, Tokenizer


logger = logging.getLogger(__name__)


class RerankStrategy(Enum):
    SIMPLE = "simple"  # Basic weight combination
    RECENCY_FIRST = "recency_first"
    IMPORTANCE_FIRST = "importance_first"
    DIVERSITY = "diversity"


@dataclass
class RerankConfig:
    """Configuration for reranking."""
    strategy: RerankStrategy = RerankStrategy.SIMPLE
    
    # Weighting for simple strategy
    similarity_weight: float = 0.5
    importance_weight: float = 0.35
    recency_weight: float = 0.15
    
    # Diversity settings
    diversity_factor: float = 0.3  # How much to penalize similar memories
    diversity_threshold: float = 0.7  # Threshold for considering memories similar
    
    # Recency half-life (days)
    recency_half_life: float = 30.0


class Reranker:
    """Advanced memory reranker."""
    
    def __init__(self, config: RerankConfig = None):
        self.config = config or RerankConfig()
        self.tokenizer = get_tokenizer()
    
    def calculate_recency_score(self, memory: Memory) -> float:
        """
        Calculate recency score:
        - Newer memories = higher score
        - Uses exponential decay
        """
        now = datetime.now(timezone.utc)
        reference_time = memory.last_used_at or memory.updated_at or memory.created_at
        
        if not reference_time:
            return 0.5
        
        days_ago = (now - reference_time).total_seconds() / (60 * 60 * 24)
        
        # Exponential decay
        recency_score = 0.5 ** (days_ago / self.config.recency_half_life)
        
        return max(0.0, min(1.0, recency_score))
    
    def calculate_diversity_penalty(
        self,
        memory: Memory,
        already_selected: List[Memory]
    ) -> float:
        """
        Calculate penalty based on similarity to already selected memories.
        Helps ensure diverse results.
        """
        if not already_selected:
            return 0.0
        
        max_similarity = 0.0
        
        for selected in already_selected:
            similarity = self._calculate_token_similarity(memory.content, selected.content)
            max_similarity = max(max_similarity, similarity)
        
        if max_similarity > self.config.diversity_threshold:
            return self.config.diversity_factor * max_similarity
        
        return 0.0
    
    def _calculate_token_similarity(self, content1: str, content2: str) -> float:
        """Simple token overlap similarity."""
        tokens1 = set(self.tokenizer.encoder.encode(content1))
        tokens2 = set(self.tokenizer.encoder.encode(content2))
        
        if not tokens1 or not tokens2:
            return 0.0
        
        intersection = tokens1.intersection(tokens2)
        union = tokens1.union(tokens2)
        
        return len(intersection) / len(union)
    
    def rerank(
        self,
        candidates: List[Tuple[Memory, float]],  # (memory, similarity_score)
        top_k: int
    ) -> List[Tuple[Memory, RetrievedMemoryScore]]:
        """
        Rerank candidate memories using configured strategy.
        
        Args:
            candidates: List of (memory, similarity_score) tuples
            top_k: Number of memories to return
        
        Returns:
            Reranked list of (memory, scores) tuples
        """
        if not candidates:
            return []
        
        logger.info(f"Reranking {len(candidates)} candidates with strategy {self.config.strategy}")
        
        # Calculate scores for all candidates
        scored = []
        for memory, similarity in candidates:
            recency = self.calculate_recency_score(memory)
            importance = memory.importance
            
            if self.config.strategy == RerankStrategy.SIMPLE:
                combined_score = (
                    self.config.similarity_weight * similarity +
                    self.config.importance_weight * importance +
                    self.config.recency_weight * recency
                )
            elif self.config.strategy == RerankStrategy.RECENCY_FIRST:
                combined_score = (
                    0.6 * recency +
                    0.3 * importance +
                    0.1 * similarity
                )
            elif self.config.strategy == RerankStrategy.IMPORTANCE_FIRST:
                combined_score = (
                    0.7 * importance +
                    0.2 * recency +
                    0.1 * similarity
                )
            else:
                combined_score = similarity
            
            score = RetrievedMemoryScore(
                similarity=similarity,
                importance=importance,
                decay=1.0 - recency,  # Recency to decay
                combined=combined_score
            )
            
            scored.append((memory, score, combined_score))
        
        # Sort by combined score
        scored.sort(key=lambda x: x[2], reverse=True)
        
        # If we want diversity, do a second pass
        if self.config.strategy == RerankStrategy.DIVERSITY:
            scored = self._rerank_with_diversity(scored, top_k)
        else:
            scored = scored[:top_k]
        
        # Format output
        result = [(mem, score) for mem, score, _ in scored]
        
        logger.info(f"Reranked to {len(result)} memories")
        
        return result
    
    def _rerank_with_diversity(
        self,
        scored: List[Tuple[Memory, RetrievedMemoryScore, float]],
        top_k: int
    ) -> List[Tuple[Memory, RetrievedMemoryScore, float]]:
        """Rerank with diversity preservation."""
        selected = []
        remaining = scored.copy()
        
        while len(selected) < top_k and remaining:
            best_idx = 0
            best_score = -1
            
            for i, (mem, score, original_score) in enumerate(remaining):
                # Calculate diversity penalty
                penalty = self.calculate_diversity_penalty(
                    mem, 
                    [s[0] for s in selected]
                )
                adjusted_score = original_score * (1 - penalty)
                
                if adjusted_score > best_score:
                    best_score = adjusted_score
                    best_idx = i
            
            selected.append(remaining.pop(best_idx))
        
        return selected


class RetrievalServiceV2(IRetrievalService):
    """Enhanced retrieval service with proper reranking."""
    
    def __init__(
        self,
        llm_service: ILLMService,
        memory_repository: IMemoryRepository,
        rerank_config: RerankConfig = None
    ):
        self.llm_service = llm_service
        self.memory_repository = memory_repository
        self.reranker = Reranker(rerank_config)
        self.tokenizer = get_tokenizer()
        
        logger.info("RetrievalServiceV2 initialized with reranking")
    
    async def retrieve_relevant_memories(
        self,
        user_id: str,
        query: str,
        top_k: int = 5,
        include_scores: bool = False,
    ) -> MemorySearchResponse:
        """
        Retrieve relevant memories with proper reranking.
        
        Pipeline:
        1. Generate query embedding
        2. Vector search for candidates (top_k * 2)
        3. Rerank using multi-factor scoring
        4. Select final top_k
        """
        start_time = time.time()
        debug_info = {}
        
        try:
            logger.info(f"Starting V2 retrieval for user {user_id}, query length={len(query)}")
            
            # Step 1: Generate embedding
            query_embedding = await self.llm_service.get_embedding(query)
            embedding_time = time.time() - start_time
            debug_info["embedding_time_ms"] = round(embedding_time * 1000, 2)
            
            # Step 2: Vector search (pgvector returns pre-calculated similarity)
            candidate_tuples = await self.memory_repository.find_similar_by_embedding(
                user_id=user_id,
                embedding=query_embedding,
                limit=top_k * 3,
                min_importance=0.1,
                include_archived=False
            )
            search_time = time.time() - start_time - embedding_time
            debug_info["search_time_ms"] = round(search_time * 1000, 2)
            debug_info["candidates_found"] = len(candidate_tuples)

            # Step 3: Rerank (similarity scores already from pgvector)
            reranked = self.reranker.rerank(candidate_tuples, top_k)
            rerank_time = time.time() - start_time - embedding_time - search_time
            debug_info["rerank_time_ms"] = round(rerank_time * 1000, 2)
            
            # Step 5: Prepare results
            retrieved = []
            for memory, scores in reranked:
                mem_response = DTOConverter.to_retrieved_memory(memory)
                if include_scores:
                    mem_response.scores = scores
                retrieved.append(mem_response)
            
            # Mark as accessed
            for memory, _ in reranked:
                await self.memory_repository.mark_accessed(memory.id)
            
            total_time = time.time() - start_time
            debug_info["total_time_ms"] = round(total_time * 1000, 2)
            
            logger.info(
                f"V2 retrieval complete: {len(retrieved)}/{len(candidate_tuples)} "
                f"memories in {debug_info['total_time_ms']}ms"
            )
            
            return MemorySearchResponse(
                query=query,
                total_found=len(candidate_tuples),
                top_k=top_k,
                retrieved=retrieved,
                retrieval_time_ms=debug_info["total_time_ms"],
                debug_info=debug_info
            )
            
        except Exception as e:
            logger.exception(f"V2 retrieval failed: {e}")
            raise
    
    async def generate_embedding_for_memory(self, memory_id: str) -> bool:
        """Generate embedding for a memory."""
        try:
            memory = await self.memory_repository.get_by_id(memory_id)
            if not memory:
                logger.warning(f"Memory not found: {memory_id}")
                return False
            
            if memory.embedding is not None:
                logger.debug(f"Memory already has embedding: {memory_id}")
                return True
            
            text_to_embed = self._prepare_text_for_embedding(memory)
            embedding = await self.llm_service.get_embedding(text_to_embed)
            
            memory.embedding = embedding
            await self.memory_repository.update(memory)
            
            logger.debug(f"Generated embedding for memory: {memory_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to generate embedding: {e}")
            return False
    
    def _prepare_text_for_embedding(self, memory: Memory) -> str:
        """Prepare text for embedding generation."""
        parts = []

        if memory.title:
            parts.append(f"Title: {memory.title}")

        if memory.memory_type:
            parts.append(f"Type: {memory.memory_type.value}")

        parts.append(f"Content: {memory.content}")

        return "\n".join(parts)
