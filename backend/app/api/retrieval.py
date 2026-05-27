from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from ..services.interfaces import IRetrievalService
from ..core import get_retrieval_service
from ..schemas.retrieval import (
    MemorySearchResponse,
    RetrievedMemory
)
import logging


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/retrieval", tags=["retrieval"])


@router.post("/search", response_model=MemorySearchResponse)
async def search_memories(
    user_id: str,
    query: str,
    top_k: int = 5,
    include_scores: bool = True,
    *,
    retrieval_service: Annotated[IRetrievalService, Depends(get_retrieval_service)]
):
    """
    Semantic search for user memories.
    
    Returns:
        Top-k memories ranked by combined similarity, importance, and time decay
    """
    try:
        result = await retrieval_service.retrieve_relevant_memories(
            user_id=user_id,
            query=query,
            top_k=top_k,
            include_scores=include_scores
        )
        return result
    except Exception as e:
        logger.error(f"Search error: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Search failed"
        )


@router.post("/embeddings/{memory_id}")
async def generate_memory_embedding(
    memory_id: str,
    retrieval_service: Annotated[IRetrievalService, Depends(get_retrieval_service)]
):
    """
    Generate or regenerate embedding for a specific memory.
    
    Useful for backfilling embeddings.
    """
    success = await retrieval_service.generate_embedding_for_memory(memory_id)
    if not success:
        raise HTTPException(
            status_code=404,
            detail="Memory not found or embedding generation failed"
        )
    return {"success": True, "memory_id": memory_id}
