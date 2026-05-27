
import logging
import math
import uuid
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone, timedelta
from .interfaces import ILifecycleService
from ..repositories.interfaces import IMemoryRepository, IMemoryEventRepository
from ..models import Memory, MemoryStatus, MemoryEventType
from ..schemas import DecayMetrics, MemoryAgeAnalysis, MemoryConflict, MemoryLifecycleSummary, MemoryLifecycleEvent, BatchOperationResult

logger = logging.getLogger(__name__)


class LifecycleService(ILifecycleService):
    def __init__(self, memory_repo, memory_event_repo):
        self.memory_repo = memory_repo
        self.memory_event_repo = memory_event_repo
        self.decay_base_rate = 0.01
        self.decay_usage_boost = 0.1
        self.decay_importance_factor = 0.5
        self.forget_threshold = 0.9
        self.pin_decay_free = True

    async def calculate_decay_score(self, memory_id):
        memory = await self.memory_repo.get_by_id(memory_id)
        if not memory:
            raise ValueError(f"Memory {memory_id} not found")
        if memory.status == MemoryStatus.PINNED and self.pin_decay_free:
            return memory.decay_score or 0.0
        now = datetime.now(timezone.utc)
        created_at = memory.created_at or now
        last_used_at = memory.last_used_at or created_at
        days_since_creation = (now - created_at).total_seconds() / 86400
        days_since_last_use = (now - last_used_at).total_seconds() / 86400
        base_decay = days_since_creation * self.decay_base_rate
        disuse_decay = math.sqrt(days_since_last_use) * 0.02
        importance_factor = (1.0 - memory.importance) * self.decay_importance_factor
        usage_factor = max(0.0, 1.0 - (memory.usage_count or 0) * self.decay_usage_boost * 0.01)
        decay_score = (base_decay + disuse_decay) * importance_factor * usage_factor
        decay_score = min(1.0, max(0.0, decay_score))
        return decay_score

    async def get_decay_metrics(self, memory_id):
        memory = await self.memory_repo.get_by_id(memory_id)
        if not memory:
            raise ValueError(f"Memory {memory_id} not found")
        now = datetime.now(timezone.utc)
        created_at = memory.created_at or now
        last_used_at = memory.last_used_at or created_at
        days_since_creation = (now - created_at).total_seconds() / 86400
        days_since_last_use = (now - last_used_at).total_seconds() / 86400
        return DecayMetrics(
            days_since_creation=days_since_creation,
            days_since_last_use=days_since_last_use,
            usage_count=memory.usage_count or 0,
            importance=memory.importance,
            decay_score=memory.decay_score or 0.0,
            is_pinned=memory.status == MemoryStatus.PINNED,
            is_active=memory.status in [MemoryStatus.ACTIVE, MemoryStatus.PINNED]
        )

    async def update_all_decay_scores(self, user_id):
        memories = await self.memory_repo.get_by_user_id(user_id, include_archived=False)
        successful = 0
        failed = 0
        details = []
        for memory in memories:
            try:
                if memory.status == MemoryStatus.PINNED and self.pin_decay_free:
                    continue
                new_decay_score = await self.calculate_decay_score(memory.id)
                memory.decay_score = new_decay_score
                memory.updated_at = datetime.now(timezone.utc)
                await self.memory_repo.update(memory)
                if new_decay_score >= self.forget_threshold and memory.status != MemoryStatus.FORGOTTEN:
                    await self.forget_memory(memory.id)
                successful += 1
                details.append({
                    "memory_id": memory.id,
                    "decay_score": new_decay_score,
                    "status": "updated"
                })
            except Exception as e:
                logger.error(f"Failed to update decay for {memory.id}: {e}")
                failed += 1
                details.append({
                    "memory_id": memory.id,
                    "error": str(e),
                    "status": "failed"
                })
        return BatchOperationResult(
            total_operations=len(memories),
            successful_operations=successful,
            failed_operations=failed,
            details=details
        )

    async def forget_memory(self, memory_id):
        memory = await self.memory_repo.get_by_id(memory_id)
        if not memory:
            return None
        if memory.status == MemoryStatus.PINNED:
            logger.warning(f"Cannot forget pinned memory {memory_id}")
            return None
        old_status = memory.status
        memory.status = MemoryStatus.FORGOTTEN
        memory.updated_at = datetime.now(timezone.utc)
        await self.memory_repo.update(memory)
        await self.record_lifecycle_event(memory_id, "forgotten",
            {"old_status": old_status.value if old_status else None},
            "Memory was automatically forgotten due to high decay score")
        return memory

    async def batch_forget(self, user_id, decay_threshold=0.9):
        memories = await self.memory_repo.get_by_user_id(user_id, include_archived=False)
        successful = 0
        failed = 0
        details = []
        for memory in memories:
            try:
                if memory.status == MemoryStatus.PINNED:
                    continue
                if memory.decay_score >= decay_threshold:
                    await self.forget_memory(memory.id)
                    successful += 1
                    details.append({
                        "memory_id": memory.id,
                        "decay_score": memory.decay_score,
                        "status": "forgotten"
                    })
            except Exception as e:
                logger.error(f"Failed to forget {memory.id}: {e}")
                failed += 1
                details.append({
                    "memory_id": memory.id,
                    "error": str(e),
                    "status": "failed"
                })
        return BatchOperationResult(
            total_operations=successful + failed,
            successful_operations=successful,
            failed_operations=failed,
            details=details
        )

    async def archive_memory(self, memory_id):
        memory = await self.memory_repo.get_by_id(memory_id)
        if not memory:
            return None
        if memory.status == MemoryStatus.PINNED:
            logger.warning(f"Cannot archive pinned memory {memory_id}")
            return None
        old_status = memory.status
        memory.status = MemoryStatus.ARCHIVED
        memory.updated_at = datetime.now(timezone.utc)
        await self.memory_repo.update(memory)
        await self.record_lifecycle_event(memory_id, "archived",
            {"old_status": old_status.value if old_status else None},
            "Memory was archived")
        return memory

    async def restore_memory(self, memory_id):
        memory = await self.memory_repo.get_by_id(memory_id)
        if not memory:
            return None
        if memory.status not in [MemoryStatus.ARCHIVED, MemoryStatus.FORGOTTEN]:
            return memory
        old_status = memory.status
        memory.status = MemoryStatus.ACTIVE
        memory.decay_score = 0.0
        memory.last_used_at = datetime.now(timezone.utc)
        memory.updated_at = datetime.now(timezone.utc)
        await self.memory_repo.update(memory)
        await self.record_lifecycle_event(memory_id, "updated",
            {"old_status": old_status.value, "new_status": "active"},
            "Memory was restored to active state")
        return memory

    async def batch_archive(self, user_id, max_age_days=365):
        memories = await self.memory_repo.get_by_user_id(user_id, include_archived=True)
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=max_age_days)
        successful = 0
        failed = 0
        details = []
        for memory in memories:
            try:
                if memory.status == MemoryStatus.PINNED:
                    continue
                if memory.status == MemoryStatus.ACTIVE and memory.created_at and memory.created_at < cutoff_date:
                    await self.archive_memory(memory.id)
                    successful += 1
                    details.append({
                        "memory_id": memory.id,
                        "created_at": memory.created_at.isoformat() if memory.created_at else None,
                        "status": "archived"
                    })
            except Exception as e:
                logger.error(f"Failed to archive {memory.id}: {e}")
                failed += 1
                details.append({
                    "memory_id": memory.id,
                    "error": str(e),
                    "status": "failed"
                })
        return BatchOperationResult(
            total_operations=successful + failed,
            successful_operations=successful,
            failed_operations=failed,
            details=details
        )

    async def pin_memory(self, memory_id):
        memory = await self.memory_repo.get_by_id(memory_id)
        if not memory:
            return None
        if memory.status == MemoryStatus.PINNED:
            return memory
        old_status = memory.status
        memory.status = MemoryStatus.PINNED
        memory.updated_at = datetime.now(timezone.utc)
        await self.memory_repo.update(memory)
        await self.record_lifecycle_event(memory_id, "pinned",
            {"old_status": old_status.value if old_status else None},
            "Memory was pinned")
        return memory

    async def unpin_memory(self, memory_id):
        memory = await self.memory_repo.get_by_id(memory_id)
        if not memory:
            return None
        if memory.status != MemoryStatus.PINNED:
            return memory
        memory.status = MemoryStatus.ACTIVE
        memory.updated_at = datetime.now(timezone.utc)
        await self.memory_repo.update(memory)
        await self.record_lifecycle_event(memory_id, "unpinned",
            {"old_status": "pinned", "new_status": "active"},
            "Memory was unpinned")
        return memory

    async def detect_conflicts(self, new_memory_content, user_id):
        memories = await self.memory_repo.get_by_user_id(user_id, include_archived=False)
        conflicts = []
        for memory in memories:
            if memory.status == MemoryStatus.PINNED:
                continue
            try:
                conflict = await self._check_single_conflict(memory, new_memory_content)
                if conflict:
                    conflicts.append(conflict)
            except Exception as e:
                logger.warning(f"Conflict check failed for {memory.id}: {e}")
        return conflicts

    async def _check_single_conflict(self, existing_memory, new_content):
        conflict_types = []
        if existing_memory.memory_type in ["preference", "goal", "identity"]:
            existing_words = set(existing_memory.content.lower().split())
            new_words = set(new_content.lower().split())
            overlap = len(existing_words & new_words)
            if overlap > 3:
                conflict_types.append("overlapping_content")
        negations = ["not", "never", "no", "won't", "don't"]
        has_negation_old = any(neg in existing_memory.content.lower() for neg in negations)
        has_negation_new = any(neg in new_content.lower() for neg in negations)
        if has_negation_old != has_negation_new:
            existing_words = set(existing_memory.content.lower().split())
            new_words = set(new_content.lower().split())
            if len(existing_words & new_words) > 2:
                conflict_types.append("potential_contradiction")
        if not conflict_types:
            return None
        return MemoryConflict(
            existing_memory_id=existing_memory.id,
            new_memory_content=new_content,
            conflict_type="+".join(conflict_types),
            confidence=0.6,
            resolution_action="archive_existing" if existing_memory.importance < 0.7 else "keep_both"
        )

    async def resolve_conflict(self, conflict):
        existing_memory = await self.memory_repo.get_by_id(conflict.existing_memory_id)
        if not existing_memory:
            return None
        if conflict.resolution_action == "overwrite":
            existing_memory.status = MemoryStatus.FORGOTTEN
            await self.memory_repo.update(existing_memory)
            await self.record_lifecycle_event(conflict.existing_memory_id, "forgotten",
                {"reason": "overwritten_by_conflict"},
                "Memory was overwritten due to conflict")
            return existing_memory
        elif conflict.resolution_action == "archive_existing":
            return await self.archive_memory(conflict.existing_memory_id)
        else:
            await self.record_lifecycle_event(conflict.existing_memory_id, "updated",
                {"action": "kept_alongside_new"},
                "Conflict detected, keeping both memories")
            return existing_memory

    async def analyze_memory_age(self, memory_id):
        memory = await self.memory_repo.get_by_id(memory_id)
        if not memory:
            raise ValueError(f"Memory {memory_id} not found")
        now = datetime.now(timezone.utc)
        created_at = memory.created_at or now
        age_days = (now - created_at).total_seconds() / 86400
        usage_frequency = (memory.usage_count or 0) / max(age_days, 1.0)
        decay_rate = (memory.decay_score or 0) / max(age_days, 1.0) if age_days > 0 else 0.0
        projected_forgotten = None
        if decay_rate > 0 and memory.status != MemoryStatus.PINNED:
            days_until_forget = max(0, (self.forget_threshold - (memory.decay_score or 0)) / decay_rate) if decay_rate > 0 else float('inf')
            if days_until_forget < float('inf'):
                projected_forgotten = now + timedelta(days=days_until_forget)
        health_score = 1.0 - (memory.decay_score or 0)
        if memory.status == MemoryStatus.PINNED:
            health_score = 1.0
        return MemoryAgeAnalysis(
            memory_id=memory_id,
            age_days=age_days,
            usage_frequency=usage_frequency,
            decay_rate=decay_rate,
            projected_forgotten_date=projected_forgotten,
            current_health_score=health_score
        )

    async def transition_status(self, memory_id, new_status):
        memory = await self.memory_repo.get_by_id(memory_id)
        if not memory:
            return None
        old_status = memory.status
        new_status_enum = MemoryStatus(new_status.lower())
        if old_status == MemoryStatus.PINNED and new_status_enum not in [MemoryStatus.ACTIVE, MemoryStatus.PINNED]:
            raise ValueError("Must unpin memory before changing status")
        if old_status == new_status_enum:
            return memory
        memory.status = new_status_enum
        memory.updated_at = datetime.now(timezone.utc)
        if new_status_enum == MemoryStatus.ACTIVE:
            memory.decay_score = max(0.0, (memory.decay_score or 0) - 0.1)
            memory.last_used_at = datetime.now(timezone.utc)
        await self.memory_repo.update(memory)
        await self.record_lifecycle_event(memory_id, "updated",
            {"old_status": old_status.value, "new_status": new_status},
            f"Memory status changed from {old_status.value} to {new_status}")
        return memory

    async def get_lifecycle_summary(self, user_id):
        memories = await self.memory_repo.get_by_user_id(user_id, include_archived=True)
        active_count = 0
        archived_count = 0
        forgotten_count = 0
        pinned_count = 0
        total_decay = 0.0
        memories_at_risk = 0
        decay_scores = []
        for memory in memories:
            if memory.status == MemoryStatus.ACTIVE:
                active_count += 1
            elif memory.status == MemoryStatus.ARCHIVED:
                archived_count += 1
            elif memory.status == MemoryStatus.FORGOTTEN:
                forgotten_count += 1
            elif memory.status == MemoryStatus.PINNED:
                pinned_count += 1
            if memory.status != MemoryStatus.PINNED:
                decay_score = memory.decay_score or 0.0
                decay_scores.append(decay_score)
                total_decay += decay_score
                if decay_score > 0.8:
                    memories_at_risk += 1
        avg_decay = total_decay / max(len(decay_scores), 1)
        sorted_memories = sorted(
            [m for m in memories if m.status != MemoryStatus.PINNED],
            key=lambda m: m.decay_score or 0, reverse=True
        )
        top_decaying = [
            {
                "memory_id": m.id,
                "decay_score": m.decay_score,
                "importance": m.importance,
                "days_old": (datetime.now(timezone.utc) - m.created_at).total_seconds() / 86400 if m.created_at else 0
            }
            for m in sorted_memories[:10]
        ]
        return MemoryLifecycleSummary(
            user_id=user_id,
            total_memories=len(memories),
            active_count=active_count,
            archived_count=archived_count,
            forgotten_count=forgotten_count,
            pinned_count=pinned_count,
            avg_decay_score=avg_decay,
            memories_at_risk=memories_at_risk,
            top_decaying=top_decaying
        )

    async def record_lifecycle_event(self, memory_id, event_type, event_data=None, description=None):
        memory = await self.memory_repo.get_by_id(memory_id)
        if not memory:
            raise ValueError(f"Memory {memory_id} not found")
        event = MemoryEvent(
            id=str(uuid.uuid4()),
            memory_id=memory_id,
            user_id=memory.user_id,
            event_type=MemoryEventType(event_type.upper()),
            event_data=event_data or {},
            description=description,
            created_at=datetime.now(timezone.utc),
        )
        event = await self.memory_event_repo.create(event)
        return MemoryLifecycleEvent(
            event_id=event.id,
            memory_id=memory_id,
            event_type=event_type,
            event_data=event_data,
            description=description,
            created_at=event.created_at
        )
