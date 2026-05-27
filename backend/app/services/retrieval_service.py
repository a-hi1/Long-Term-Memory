import time
import logging
from typing import List
from datetime import datetime, timezone
from .interfaces import IRetrievalService, ILLMService
from ..repositories.interfaces import IMemoryRepository
from ..models import Memory
from ..schemas import RetrievedMemory, RetrievedMemoryScore, MemorySearchResponse
from ..mappers import DTOConverter


logger = logging.getLogger(__name__)


class RetrievalService(IRetrievalService):
    """Semantic retrieval service with multi-factor ranking."""
    
    def __init__(
        self,
        llm_service: ILLMService,
        memory_repository: IMemoryRepository
    ):
        self.llm_service = llm_service
        self.memory_repository = memory_repository
        
        # Weights for combined scoring
        self.similarity_weight = 0.5
        self.importance_weight = 0.35
        self.decay_weight = 0.15
        
        # Time decay parameters
        self.decay_half_life_days = 30.0  # 30-day half-life
        
    async def retrieve_relevant_memories(
        self,
        user_id: str,
        query: str,
        top_k: int = 5,
        include_scores: bool = False
    ) -> MemorySearchResponse:
        start_time = time.time()
        debug_info = {}
        
        try:
            logger.info(f"Starting retrieval for user {user_id}")
            
            # 1. Generate embedding for query
            query_embedding = await self.llm_service.get_embedding(query)
            embedding_time = time.time() - start_time
            debug_info["embedding_time_ms"] = round(embedding_time * 1000, 2)
            
            # 2. Semantic search (pgvector returns pre-calculated similarity)
            candidate_tuples = await self.memory_repository.find_similar_by_embedding(
                user_id=user_id,
                embedding=query_embedding,
                limit=top_k * 2,
                min_importance=0.1,
                include_archived=False
            )
            search_time = time.time() - start_time - embedding_time
            debug_info["search_time_ms"] = round(search_time * 1000, 2)
            debug_info["initial_candidates"] = len(candidate_tuples)

            # 3. Calculate combined scores using pre-calculated similarity
            scored_memories = []
            for memory, similarity in candidate_tuples:
                scores = self._calculate_scores_from_similarity(memory, similarity)
                scored_memories.append((memory, scores))

            # 4. Sort by combined score
            scored_memories.sort(key=lambda x: x[1].combined, reverse=True)

            # 5. Select top-k
            top_memories = scored_memories[:top_k]
            
            # 6. Convert to response
            retrieved = []
            for memory, scores in top_memories:
                mem_response = DTOConverter.to_retrieved_memory(memory)
                if include_scores:
                    mem_response.scores = scores
                retrieved.append(mem_response)
            
            # Mark memories as accessed
            for memory, _ in top_memories:
                await self.memory_repository.mark_accessed(memory.id)
            
            total_time = time.time() - start_time
            debug_info["total_time_ms"] = round(total_time * 1000, 2)
            debug_info["ranking"] = {
                "similarity_weight": self.similarity_weight,
                "importance_weight": self.importance_weight,
                "decay_weight": self.decay_weight
            }
            
            logger.info(f"Retrieval complete: {len(retrieved)} memories found in {debug_info['total_time_ms']}ms")
            
            return MemorySearchResponse(
                query=query,
                total_found=len(candidate_tuples),
                top_k=top_k,
                retrieved=retrieved,
                retrieval_time_ms=debug_info["total_time_ms"],
                debug_info=debug_info
            )
            
        except Exception as e:
            logger.error(f"Retrieval error: {e}", exc_info=True)
            raise
    
    async def generate_embedding_for_memory(self, memory_id: str) -> bool:
        try:
            memory = await self.memory_repository.get_by_id(memory_id)
            if not memory:
                logger.warning(f"Memory not found: {memory_id}")
                return False
            
            if memory.embedding is not None:
                logger.debug(f"Memory already has embedding: {memory_id}")
                return True
            
            # Combine title and content for better embedding
            full_text = f"Title: {memory.title}\nContent: {memory.content}"
            embedding = await self.llm_service.get_embedding(full_text)
            
            memory.embedding = embedding
            await self.memory_repository.update(memory)
            
            logger.debug(f"Generated embedding for memory: {memory_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to generate embedding: {e}")
            return False
    
    def _calculate_scores_from_similarity(
        self,
        memory: Memory,
        similarity: float
    ) -> RetrievedMemoryScore:
        decay = self._calculate_decay(memory)
        combined = (
            self.similarity_weight * similarity +
            self.importance_weight * memory.importance +
            self.decay_weight * decay
        )
        return RetrievedMemoryScore(
            similarity=similarity,
            importance=memory.importance,
            decay=decay,
            combined=combined
        )

    def _calculate_decay(self, memory: Memory) -> float:
        """Calculate time decay factor."""
        now = datetime.now(timezone.utc)
        reference_time = memory.updated_at or memory.created_at
        
        days_ago = (now - reference_time).total_seconds() / (60 * 60 * 24)
        
        # Exponential decay: 0.5^(days_ago / half_life)
        decay_factor = 0.5 ** (days_ago / self.decay_half_life_days)
        return decay_factor
