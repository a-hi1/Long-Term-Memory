from fastapi import APIRouter, Depends, HTTPException
from ..core.dependencies import get_lifecycle_service, get_memory_compression_service
from ..workers.scheduler import get_scheduler_status, run_job_now
from ..workers.persona_scheduler import get_persona_scheduler

router = APIRouter(prefix="/api/lifecycle", tags=["lifecycle"])


@router.get("/scheduler/status")
async def scheduler_status():
    return get_scheduler_status()


@router.get("/scheduler/persona")
async def persona_scheduler_status():
    return get_persona_scheduler().get_status()


@router.post("/scheduler/run/{job_id}")
async def run_job(job_id: str):
    result = await run_job_now(job_id)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result.get("error", "Job failed"))
    return result


@router.post("/persona/flush/{user_id}")
async def flush_persona(user_id: str):
    flushed = await get_persona_scheduler().flush_user(user_id)
    return {"flushed": flushed, "user_id": user_id}


@router.get("/summary/{user_id}")
async def lifecycle_summary(
    user_id: str,
    lifecycle_service=Depends(get_lifecycle_service),
):
    return await lifecycle_service.get_lifecycle_summary(user_id)


@router.post("/decay/update/{user_id}")
async def update_decay(
    user_id: str,
    lifecycle_service=Depends(get_lifecycle_service),
):
    result = await lifecycle_service.update_all_decay_scores(user_id)
    return {
        "successful": result.successful_operations,
        "failed": result.failed_operations,
        "errors": result.errors,
        "memory_states": result.memory_states,
    }


@router.post("/forget/batch/{user_id}")
async def batch_forget(
    user_id: str,
    threshold: float = 0.9,
    lifecycle_service=Depends(get_lifecycle_service),
):
    result = await lifecycle_service.batch_forget(user_id, decay_threshold=threshold)
    return {
        "successful": result.successful_operations,
        "failed": result.failed_operations,
        "errors": result.errors,
    }


@router.post("/archive/batch/{user_id}")
async def batch_archive(
    user_id: str,
    max_age_days: int = 365,
    lifecycle_service=Depends(get_lifecycle_service),
):
    result = await lifecycle_service.batch_archive(user_id, max_age_days=max_age_days)
    return {
        "successful": result.successful_operations,
        "failed": result.failed_operations,
        "errors": result.errors,
    }


@router.get("/memory/{memory_id}/age")
async def memory_age(
    memory_id: str,
    lifecycle_service=Depends(get_lifecycle_service),
):
    return await lifecycle_service.analyze_memory_age(memory_id)


@router.post("/memory/{memory_id}/pin")
async def pin_memory(
    memory_id: str,
    lifecycle_service=Depends(get_lifecycle_service),
):
    memory = await lifecycle_service.pin_memory(memory_id)
    return {"status": memory.status, "decay_score": memory.decay_score}


@router.post("/memory/{memory_id}/unpin")
async def unpin_memory(
    memory_id: str,
    lifecycle_service=Depends(get_lifecycle_service),
):
    memory = await lifecycle_service.unpin_memory(memory_id)
    return {"status": memory.status}


@router.post("/memory/{memory_id}/restore")
async def restore_memory(
    memory_id: str,
    lifecycle_service=Depends(get_lifecycle_service),
):
    memory = await lifecycle_service.restore_memory(memory_id)
    return {"status": memory.status, "decay_score": memory.decay_score}


@router.post("/compression/run/{user_id}")
async def run_compression(
    user_id: str,
    compression_service=Depends(get_memory_compression_service),
):
    result = await compression_service.compress_user_memories(user_id)
    return result
