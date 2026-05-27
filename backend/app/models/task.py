from sqlalchemy import (
    Column, String, DateTime, ForeignKey, Text, Enum as SQLEnum,
    Integer, Index
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from ..database import Base
from .enums import TaskStatus


class Task(Base):
    """Task model for tracking work items."""
    __tablename__ = "tasks"

    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    conversation_id = Column(String, ForeignKey("conversations.id"), nullable=True, index=True)
    memory_id = Column(String, ForeignKey("memories.id"), nullable=True, index=True)

    # Task content
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)

    # Task state
    status = Column(SQLEnum(TaskStatus), nullable=False, default=TaskStatus.TODO, index=True)
    priority = Column(Integer, nullable=False, default=0, index=True)  # 0 - 10, higher is more important

    # Timing
    due_date = Column(DateTime(timezone=True), nullable=True, index=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Audit fields
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="tasks")
    conversation = relationship("Conversation")
    memory = relationship("Memory")

    # Indexes
    __table_args__ = (
        Index('idx_tasks_user_status_priority', 'user_id', 'status', 'priority'),
        Index('idx_tasks_user_due_date', 'user_id', 'status', 'due_date'),
    )
