
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from ..models import MemoryStatus, MemoryType


class DecayMetrics(BaseModel):
    """Decay calculation metrics for a memory."""
    days_since_creation: float
    days_since_last_use: float
    usage_count: int
    importance: float
    decay_score: float
    is_pinned: bool
    is_active: bool


class MemoryAgeAnalysis(BaseModel):
    """Analysis of memory aging."""
    memory_id: str
    age_days: float
    usage_frequency: float
    decay_rate: float
    projected_forgotten_date: Optional[datetime] = None
    current_health_score: float


class LifecycleUpdate(BaseModel):
    """Request to update memory lifecycle properties."""
    importance: Optional[float] = None
    status: Optional[MemoryStatus] = None
    decay_score: Optional[float] = None


class MemoryConflict(BaseModel):
    """Represents a detected memory conflict."""
    existing_memory_id: str
    new_memory_content: str
    conflict_type: str  # e.g., "overlapping_preference", "contradicting_fact"
    confidence: float
    resolution_action: str  # "overwrite", "archive_existing", "keep_both"


class MemoryLifecycleSummary(BaseModel):
    """Summary of memory lifecycle state for a user."""
    user_id: str
    total_memories: int
    active_count: int
    archived_count: int
    forgotten_count: int
    pinned_count: int
    avg_decay_score: float
    memories_at_risk: int  # Memories with decay_score > 0.8
    top_decaying: List[Dict[str, Any]]  # Top 10 memories decaying fastest


class MemoryLifecycleEvent(BaseModel):
    """Response for a lifecycle event."""
    event_id: str
    memory_id: str
    event_type: str
    event_data: Optional[Dict[str, Any]] = None
    description: Optional[str] = None
    created_at: datetime


class BatchOperationResult(BaseModel):
    """Result of a batch lifecycle operation."""
    total_operations: int
    successful_operations: int
    failed_operations: int
    details: List[Dict[str, Any]]

