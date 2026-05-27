from sqlalchemy import (
    Column, String, DateTime, ForeignKey, Text, Enum as SQLEnum, Index, JSON
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from ..database import Base
from .enums import MemoryEventType


class MemoryEvent(Base):
    """Tracks all lifecycle events for a memory."""
    __tablename__ = "memory_events"

    id = Column(String, primary_key=True, index=True)
    memory_id = Column(String, ForeignKey("memories.id"), nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)

    event_type = Column(SQLEnum(MemoryEventType), nullable=False, index=True)
    event_data = Column(JSON, nullable=True)  # Optional additional context for the event

    description = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    # Relationships
    memory = relationship("Memory", back_populates="memory_events")

    # Indexes
    __table_args__ = (
        Index('idx_memory_events_memory_type', 'memory_id', 'event_type'),
        Index('idx_memory_events_user_time', 'user_id', 'created_at'),
    )
