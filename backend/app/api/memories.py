from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from ..core import get_memory_repository, get_persona_profile_repository, get_user_repository, get_memory_service
from ..repositories.interfaces import IMemoryRepository, IPersonaProfileRepository, IUserRepository
from ..services.interfaces import IMemoryService
from ..models import MemoryType, MemoryCategory
import logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/memories", tags=["memories"])


def _memory_to_dict(m) -> dict:
    return {
        "id": m.id,
        "user_id": m.user_id,
        "title": m.title,
        "content": m.content,
        "memory_type": m.memory_type.value if m.memory_type else None,
        "category": m.category.value if m.category else None,
        "importance": m.importance,
        "confidence": m.confidence,
        "status": m.status.value if m.status else None,
        "usage_count": m.usage_count or 0,
        "decay_score": m.decay_score or 0.0,
        "embedding_status": getattr(m, "embedding_status", "unknown") or "unknown",
        "embedding_retry_count": getattr(m, "embedding_retry_count", 0) or 0,
        "embedding_last_error": getattr(m, "embedding_last_error", None),
        "created_at": m.created_at.isoformat() if m.created_at else None,
        "updated_at": m.updated_at.isoformat() if m.updated_at else None,
    }


@router.get("/user/{user_id}")
async def get_user_memories(
    user_id: str,
    status: Optional[str] = Query(None, description="Filter by status: active, pinned, archived, forgotten"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    memory_repo: Annotated[IMemoryRepository, Depends(get_memory_repository)] = None,
):
    try:
        logger.info(f"Fetching memories for user: {user_id}")
        include_archived = status == "archived"
        memories = await memory_repo.get_by_user_id(
            user_id=user_id,
            include_archived=include_archived,
            limit=limit,
            offset=offset,
        )

        logger.info(f"Found {len(memories)} memories")

        if status and status != "archived":
            memories = [m for m in memories if m.status.value == status]

        return {
            "memories": [_memory_to_dict(m) for m in memories],
            "total": len(memories),
        }
    except Exception as e:
        logger.error(f"Error fetching memories: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to fetch memories")


@router.get("/user/{user_id}/embedding-status")
async def get_embedding_status(
    user_id: str,
    memory_service: Annotated[IMemoryService, Depends(get_memory_service)] = None,
):
    try:
        summary = await memory_service.get_embedding_status_summary(user_id)
        return summary
    except Exception as e:
        logger.error(f"Error fetching embedding status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to fetch embedding status")


@router.post("/embedding-repair")
async def trigger_embedding_repair(
    batch_size: int = Query(20, ge=1, le=100),
    memory_service: Annotated[IMemoryService, Depends(get_memory_service)] = None,
):
    try:
        logger.info(f"Manual embedding repair triggered (batch_size={batch_size})")
        result = await memory_service.repair_failed_embeddings(batch_size=batch_size)
        return result
    except Exception as e:
        logger.error(f"Error in embedding repair: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to run embedding repair")


@router.delete("/{memory_id}")
async def delete_memory(
    memory_id: str,
    memory_repo: Annotated[IMemoryRepository, Depends(get_memory_repository)] = None,
):
    try:
        logger.info(f"Deleting memory: {memory_id}")
        deleted = await memory_repo.delete(memory_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Memory not found")
        logger.info(f"Deleted memory: {memory_id}")
        return {"status": "deleted", "id": memory_id}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting memory: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to delete memory")


@router.get("/user/{user_id}/persona")
async def get_user_persona(
    user_id: str,
    persona_repo: Annotated[IPersonaProfileRepository, Depends(get_persona_profile_repository)] = None,
):
    try:
        logger.info(f"Fetching persona for user: {user_id}")
        persona = await persona_repo.get_by_user_id(user_id)

        if not persona:
            logger.info("No persona found")
            return {
                "id": None,
                "user_id": user_id,
                "bio": "",
                "key_facts": [],
                "work_style": "",
                "interests": [],
                "communication_style": "",
                "expertise_areas": [],
            }

        logger.info(f"Found persona: {persona.id}")
        return {
            "id": persona.id,
            "user_id": persona.user_id,
            "bio": persona.bio or "",
            "key_facts": persona.key_facts or [],
            "work_style": persona.work_style or "",
            "interests": persona.interests or [],
            "communication_style": persona.communication_style or "",
            "expertise_areas": persona.expertise_areas or [],
        }
    except Exception as e:
        logger.error(f"Error fetching persona: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to fetch persona")


@router.post("/user/{user_id}/manual")
async def create_manual_memory(
    user_id: str,
    title: str = Query(..., description="Memory title"),
    content: str = Query(..., description="Memory content"),
    memory_type: str = Query("other", description="Memory type"),
    category: str = Query("other", description="Memory category"),
    importance: float = Query(0.5, ge=0.0, le=1.0, description="Importance score"),
    confidence: float = Query(0.8, ge=0.0, le=1.0, description="Confidence score"),
    memory_service: Annotated[IMemoryService, Depends(get_memory_service)] = None,
    user_repo: Annotated[IUserRepository, Depends(get_user_repository)] = None,
):
    try:
        logger.info(f"Creating manual memory for user {user_id}")

        user = await user_repo.get_by_id(user_id)
        if not user:
            await user_repo.create(
                user_id=user_id,
                email=f"{user_id}@example.com",
                display_name=f"User {user_id}",
            )
            logger.info(f"Created new user: {user_id}")

        memory_type_enum = MemoryType(memory_type.lower())
        category_enum = MemoryCategory(category.lower())

        memory = await memory_service.create_memory(
            user_id=user_id,
            title=title,
            content=content,
            memory_type=memory_type_enum,
            category=category_enum,
            importance=importance,
            confidence=confidence,
            conversation_id=None,
        )

        logger.info(f"Created manual memory: {memory.id}")
        return {
            "memory_id": memory.id,
            "status": "created",
            "embedding_status": memory.embedding_status,
        }
    except Exception as e:
        logger.error(f"Error creating manual memory: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to create memory")
