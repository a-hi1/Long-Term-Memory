from sqlalchemy import (
    Column, String, DateTime, ForeignKey, Text, Enum as SQLEnum, Index, Integer, Boolean
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from ..database import Base
from .enums import SummaryType


class Summary(Base):
    """Summaries of conversations or time periods."""
    __tablename__ = "summaries"

    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    conversation_id = Column(String, ForeignKey("conversations.id"), nullable=True, index=True)
    memory_id = Column(String, ForeignKey("memories.id"), nullable=True, index=True)

    summary_type = Column(SQLEnum(SummaryType), nullable=False, index=True)

    # Summary content
    title = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    key_points = Column(Text, nullable=True)  # JSON or newline-separated key points

    # Time range (for daily/weekly summaries)
    start_date = Column(DateTime(timezone=True), nullable=True)
    end_date = Column(DateTime(timezone=True), nullable=True)

    # Metadata
    version = Column(Integer, nullable=False, default=1)
    is_latest = Column(Boolean, nullable=False, default=True)

    # Audit fields
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="summaries")
    conversation = relationship("Conversation")
    memory = relationship("Memory")

    # Indexes
    __table_args__ = (
        Index('idx_summaries_user_type_date', 'user_id', 'summary_type', 'created_at'),
        Index('idx_summaries_conversation', 'conversation_id', 'summary_type'),
    )
