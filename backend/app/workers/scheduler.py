import logging
import asyncio
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from apscheduler.events import EVENT_JOB_EXECUTED, EVENT_JOB_ERROR

from ..database import AsyncSessionLocal
from ..repositories.memory_repository import MemoryRepository
from ..repositories.memory_event_repository import MemoryEventRepository
from ..repositories.user_repository import UserRepository
from ..services.lifecycle_service import LifecycleService
from ..services.memory_compression_service import MemoryCompressionService
from ..services.memory_service import MemoryService
from ..services.llm_service import LLMService
from ..services.prompt_service import PromptService
from ..config import get_settings

logger = logging.getLogger(__name__)

_scheduler: Optional[AsyncIOScheduler] = None
_job_execution_log: List[Dict[str, Any]] = []
MAX_LOG_ENTRIES = 100


def _log_job_event(event):
    entry = {
        "job_id": event.job_id,
        "scheduled_run_time": event.scheduled_run_time.isoformat() if event.scheduled_run_time else None,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if hasattr(event, "exception") and event.exception:
        entry["status"] = "error"
        entry["error"] = str(event.exception)
        logger.error(f"Job {event.job_id} failed: {event.exception}")
    else:
        entry["status"] = "success"
        logger.info(f"Job {event.job_id} completed")
    _job_execution_log.append(entry)
    if len(_job_execution_log) > MAX_LOG_ENTRIES:
        _job_execution_log.pop(0)


async def _create_lifecycle_service():
    session = AsyncSessionLocal()
    memory_repo = MemoryRepository(session)
    event_repo = MemoryEventRepository(session)
    return LifecycleService(memory_repo, event_repo), session


async def _decay_update_job():
    logger.info("[Scheduler] Starting decay score update job")
    service, session = await _create_lifecycle_service()
    try:
        user_repo = UserRepository(session)
        users = await user_repo.get_all()
        total_updated = 0
        total_forgotten = 0
        for user in users:
            try:
                result = await service.update_all_decay_scores(user.id)
                total_updated += result.successful_operations
                total_forgotten += result.failed_operations
            except Exception as e:
                logger.error(f"[Scheduler] Decay update failed for user {user.id}: {e}")
        logger.info(f"[Scheduler] Decay update complete: {total_updated} updated, {total_forgotten} forgotten")
    except Exception as e:
        logger.error(f"[Scheduler] Decay update job failed: {e}")
    finally:
        await session.close()


async def _batch_archive_job():
    settings = get_settings()
    logger.info(f"[Scheduler] Starting batch archive job (max_age={settings.ARCHIVE_MAX_AGE_DAYS} days)")
    service, session = await _create_lifecycle_service()
    try:
        user_repo = UserRepository(session)
        users = await user_repo.get_all()
        total_archived = 0
        for user in users:
            try:
                result = await service.batch_archive(user.id, max_age_days=settings.ARCHIVE_MAX_AGE_DAYS)
                total_archived += result.successful_operations
            except Exception as e:
                logger.error(f"[Scheduler] Archive failed for user {user.id}: {e}")
        logger.info(f"[Scheduler] Batch archive complete: {total_archived} archived")
    except Exception as e:
        logger.error(f"[Scheduler] Batch archive job failed: {e}")
    finally:
        await session.close()


async def _batch_forget_job():
    settings = get_settings()
    logger.info(f"[Scheduler] Starting batch forget job (threshold={settings.FORGET_DECAY_THRESHOLD})")
    service, session = await _create_lifecycle_service()
    try:
        user_repo = UserRepository(session)
        users = await user_repo.get_all()
        total_forgotten = 0
        for user in users:
            try:
                result = await service.batch_forget(user.id, decay_threshold=settings.FORGET_DECAY_THRESHOLD)
                total_forgotten += result.successful_operations
            except Exception as e:
                logger.error(f"[Scheduler] Forget failed for user {user.id}: {e}")
        logger.info(f"[Scheduler] Batch forget complete: {total_forgotten} forgotten")
    except Exception as e:
        logger.error(f"[Scheduler] Batch forget job failed: {e}")
    finally:
        await session.close()


async def _usage_stats_job():
    logger.info("[Scheduler] Starting usage stats update job")
    service, session = await _create_lifecycle_service()
    try:
        user_repo = UserRepository(session)
        users = await user_repo.get_all()
        for user in users:
            try:
                summary = await service.get_lifecycle_summary(user.id)
                logger.info(
                    f"[Scheduler] User {user.id}: "
                    f"active={summary.active_count}, archived={summary.archived_count}, "
                    f"forgotten={summary.forgotten_count}, pinned={summary.pinned_count}, "
                    f"avg_decay={summary.avg_decay_score:.3f}, at_risk={summary.memories_at_risk}"
                )
            except Exception as e:
                logger.error(f"[Scheduler] Usage stats failed for user {user.id}: {e}")
    except Exception as e:
        logger.error(f"[Scheduler] Usage stats job failed: {e}")
    finally:
        await session.close()


async def _memory_compression_job():
    settings = get_settings()
    if not settings.COMPRESSION_ENABLED:
        logger.info("[Scheduler] Memory compression disabled, skipping")
        return

    logger.info("[Scheduler] Starting memory compression job")
    session = AsyncSessionLocal()
    try:
        memory_repo = MemoryRepository(session)
        event_repo = MemoryEventRepository(session)
        llm_service = LLMService()
        prompt_service = PromptService()
        memory_service = MemoryService(memory_repo, llm_service)
        compression_service = MemoryCompressionService(
            memory_repository=memory_repo,
            memory_event_repository=event_repo,
            memory_service=memory_service,
            llm_service=llm_service,
            prompt_service=prompt_service,
        )

        user_repo = UserRepository(session)
        users = await user_repo.get_all()
        total_compressed = 0
        total_archived = 0
        for user in users:
            try:
                result = await compression_service.compress_user_memories(user.id)
                if not result.get("skipped"):
                    total_compressed += result.get("compressed_memories_created", 0)
                    total_archived += result.get("original_memories_archived", 0)
            except Exception as e:
                logger.error(f"[Scheduler] Compression failed for user {user.id}: {e}")
        logger.info(f"[Scheduler] Memory compression complete: {total_compressed} compressed, {total_archived} archived")
    except Exception as e:
        logger.error(f"[Scheduler] Memory compression job failed: {e}")
    finally:
        await session.close()


async def _embedding_repair_job():
    settings = get_settings()
    logger.info(f"[Scheduler] Starting embedding repair job (batch_size={settings.EMBEDDING_REPAIR_BATCH_SIZE})")
    session = AsyncSessionLocal()
    try:
        memory_repo = MemoryRepository(session)
        llm_service = LLMService()
        memory_service = MemoryService(memory_repo, llm_service)

        result = await memory_service.repair_failed_embeddings(
            batch_size=settings.EMBEDDING_REPAIR_BATCH_SIZE
        )
        logger.info(
            f"[Scheduler] Embedding repair complete: "
            f"checked={result['checked']}, repaired={result['repaired']}, "
            f"still_failed={result['still_failed']}"
        )
    except Exception as e:
        logger.error(f"[Scheduler] Embedding repair job failed: {e}")
    finally:
        await session.close()


def start_scheduler():
    global _scheduler
    settings = get_settings()

    if not settings.SCHEDULER_ENABLED:
        logger.info("[Scheduler] Scheduler disabled via config")
        return

    if _scheduler is not None and _scheduler.running:
        logger.warning("[Scheduler] Scheduler already running, skipping start")
        return

    _scheduler = AsyncIOScheduler(
        job_defaults={
            "coalesce": True,
            "max_instances": 1,
            "misfire_grace_time": 300,
        }
    )

    _scheduler.add_listener(_log_job_event, EVENT_JOB_EXECUTED | EVENT_JOB_ERROR)

    interval_hours = settings.DECAY_UPDATE_INTERVAL_HOURS

    _scheduler.add_job(
        _decay_update_job,
        trigger=IntervalTrigger(hours=interval_hours),
        id="decay_update",
        name="Decay Score Update",
        replace_existing=True,
    )

    _scheduler.add_job(
        _batch_forget_job,
        trigger=IntervalTrigger(hours=interval_hours),
        id="batch_forget",
        name="Batch Forget",
        replace_existing=True,
    )

    _scheduler.add_job(
        _batch_archive_job,
        trigger=CronTrigger(hour=3, minute=0),
        id="batch_archive",
        name="Batch Archive (daily)",
        replace_existing=True,
    )

    _scheduler.add_job(
        _usage_stats_job,
        trigger=CronTrigger(hour=0, minute=0),
        id="usage_stats",
        name="Usage Stats Summary (daily)",
        replace_existing=True,
    )

    _scheduler.add_job(
        _memory_compression_job,
        trigger=CronTrigger(hour=4, minute=0),
        id="memory_compression",
        name="Memory Compression (daily)",
        replace_existing=True,
    )

    _scheduler.add_job(
        _embedding_repair_job,
        trigger=IntervalTrigger(minutes=settings.EMBEDDING_REPAIR_INTERVAL_MINUTES),
        id="embedding_repair",
        name="Embedding Repair (periodic)",
        replace_existing=True,
    )

    _scheduler.start()
    logger.info(
        f"[Scheduler] Started with {len(_scheduler.get_jobs())} jobs: "
        f"decay_interval={interval_hours}h, "
        f"archive_max_age={settings.ARCHIVE_MAX_AGE_DAYS}d, "
        f"forget_threshold={settings.FORGET_DECAY_THRESHOLD}, "
        f"compression_enabled={settings.COMPRESSION_ENABLED}"
    )
    for job in _scheduler.get_jobs():
        logger.info(f"[Scheduler]   - {job.id}: next_run={job.next_run_time}")


def shutdown_scheduler():
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("[Scheduler] Shut down")
    _scheduler = None


def get_scheduler_status() -> Dict[str, Any]:
    if _scheduler is None:
        return {"running": False, "jobs": [], "recent_executions": []}

    jobs = []
    for job in _scheduler.get_jobs():
        jobs.append({
            "id": job.id,
            "name": job.name,
            "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
            "trigger": str(job.trigger),
        })

    return {
        "running": _scheduler.running,
        "jobs": jobs,
        "recent_executions": list(reversed(_job_execution_log[-20:])),
    }


async def run_job_now(job_id: str) -> Dict[str, Any]:
    if _scheduler is None:
        return {"success": False, "error": "Scheduler not running"}

    job = _scheduler.get_job(job_id)
    if job is None:
        return {"success": False, "error": f"Job '{job_id}' not found"}

    try:
        await job.func()
        return {"success": True, "job_id": job_id}
    except Exception as e:
        logger.error(f"[Scheduler] Manual job '{job_id}' failed: {e}")
        return {"success": False, "error": str(e)}
