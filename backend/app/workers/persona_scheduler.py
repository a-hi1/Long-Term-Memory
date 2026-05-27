import asyncio
import logging
from typing import Dict, Optional, Set
from datetime import datetime, timezone

from ..models import MemoryType
from ..config import get_settings

logger = logging.getLogger(__name__)

TRIGGER_TYPES: Set[str] = {
    MemoryType.PREFERENCE.value,
    MemoryType.PROJECT_CONTEXT.value,
    MemoryType.GOAL.value,
}


def should_trigger_persona_update(memory_type: str, importance: float) -> bool:
    if memory_type in TRIGGER_TYPES:
        return True
    settings = get_settings()
    if importance >= settings.PERSONA_HIGH_IMPORTANCE_THRESHOLD:
        return True
    return False


class PersonaUpdateScheduler:
    def __init__(self, persona_service=None, debounce_seconds: int = 300):
        self._persona_service = persona_service
        self._debounce_seconds = debounce_seconds
        self._pending_tasks: Dict[str, asyncio.Task] = {}
        self._trigger_log: list = []
        self._max_log = 50

    def set_persona_service(self, persona_service):
        self._persona_service = persona_service

    async def schedule_update(
        self,
        user_id: str,
        memory_id: str,
        memory_type: str,
        importance: float,
        reason: str = "",
    ):
        if self._persona_service is None:
            logger.warning("[PersonaScheduler] persona_service not set, skipping")
            return

        log_entry = {
            "user_id": user_id,
            "memory_id": memory_id,
            "memory_type": memory_type,
            "importance": importance,
            "reason": reason,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": "scheduled",
        }
        self._trigger_log.append(log_entry)
        if len(self._trigger_log) > self._max_log:
            self._trigger_log.pop(0)

        if user_id in self._pending_tasks:
            self._pending_tasks[user_id].cancel()
            logger.info(
                f"[PersonaScheduler] Debounced: user={user_id} "
                f"cancelled previous task, rescheduling"
            )
            log_entry["action"] = "debounced (cancelled previous)"

        task = asyncio.create_task(
            self._debounced_update(user_id, memory_id, memory_type, importance, reason)
        )
        self._pending_tasks[user_id] = task

        logger.info(
            f"[PersonaScheduler] Scheduled persona update for user={user_id} "
            f"in {self._debounce_seconds}s (trigger: {memory_type}, "
            f"importance={importance:.2f}, reason={reason})"
        )

    async def _debounced_update(
        self,
        user_id: str,
        memory_id: str,
        memory_type: str,
        importance: float,
        reason: str,
    ):
        try:
            await asyncio.sleep(self._debounce_seconds)

            logger.info(
                f"[PersonaScheduler] Debounce elapsed, executing persona refresh "
                f"for user={user_id} (original trigger: {memory_type}, "
                f"memory={memory_id})"
            )

            result = await self._persona_service.refresh_persona(
                user_id=user_id, force=True
            )

            logger.info(
                f"[PersonaScheduler] Persona refreshed for user={user_id} "
                f"(confidence={result.confidence_score:.2f})"
            )

        except asyncio.CancelledError:
            logger.debug(f"[PersonaScheduler] Task cancelled for user={user_id}")
        except Exception as e:
            logger.error(
                f"[PersonaScheduler] Failed to refresh persona for user={user_id}: {e}",
                exc_info=True,
            )
        finally:
            self._pending_tasks.pop(user_id, None)

    def get_status(self) -> dict:
        return {
            "debounce_seconds": self._debounce_seconds,
            "pending_users": list(self._pending_tasks.keys()),
            "recent_triggers": list(reversed(self._trigger_log[-10:])),
        }

    async def flush_user(self, user_id: str) -> bool:
        if user_id in self._pending_tasks:
            task = self._pending_tasks[user_id]
            task.cancel()
            try:
                await self._persona_service.refresh_persona(
                    user_id=user_id, force=True
                )
                logger.info(f"[PersonaScheduler] Flushed persona update for user={user_id}")
                return True
            except Exception as e:
                logger.error(f"[PersonaScheduler] Flush failed for user={user_id}: {e}")
                return False
            finally:
                self._pending_tasks.pop(user_id, None)
        return False

    def shutdown(self):
        for user_id, task in self._pending_tasks.items():
            task.cancel()
        self._pending_tasks.clear()
        logger.info("[PersonaScheduler] Shut down")


_persona_scheduler: Optional[PersonaUpdateScheduler] = None


def get_persona_scheduler() -> PersonaUpdateScheduler:
    global _persona_scheduler
    if _persona_scheduler is None:
        settings = get_settings()
        _persona_scheduler = PersonaUpdateScheduler(
            debounce_seconds=settings.PERSONA_DEBOUNCE_SECONDS,
        )
    return _persona_scheduler
