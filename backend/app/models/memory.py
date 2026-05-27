from sqlalchemy import (
    Column, String, DateTime, ForeignKey, Text, Enum as SQLEnum,
    Integer, Float, Boolean, Index, CheckConstraint
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from ..database import Base, is_sqlite
from .enums import MemoryType, MemoryCategory, MemoryStatus, EmbeddingStatus
import json

if is_sqlite:
    from sqlalchemy import String
    VectorType = String
else:
    from pgvector.sqlalchemy import Vector
    VectorType = Vector


class Memory(Base):
    """Core long-term memory model."""
    __tablename__ = "memories"

    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    conversation_id = Column(String, ForeignKey("conversations.id"), nullable=True, index=True)
    source_message_id = Column(String, ForeignKey("messages.id"), nullable=True, index=True)

    # Memory classification
    memory_type = Column(SQLEnum(MemoryType), nullable=False, index=True)
    category = Column(SQLEnum(MemoryCategory), nullable=False, index=True)

    # Memory content
    content = Column(Text, nullable=False)
    title = Column(String, nullable=True)  # Optional summary/title for the memory

    # Memory lifecycle and quality metrics
    importance = Column(Float, nullable=False, default=0.5, index=True)  # 0.0 - 1.0
    confidence = Column(Float, nullable=False, default=0.8, index=True)  # 0.0 - 1.0
    status = Column(SQLEnum(MemoryStatus), nullable=False, default=MemoryStatus.ACTIVE, index=True)

    # Usage tracking
    usage_count = Column(Integer, nullable=False, default=0)
    last_used_at = Column(DateTime(timezone=True), nullable=True)

    # Decay tracking (for forgetting mechanism)
    decay_score = Column(Float, nullable=False, default=0.0)

    # Vector embedding for semantic search
    if is_sqlite:
        embedding = Column(String, nullable=True)  # 存储 JSON 数组
        
        @property
        def embedding_vector(self):
            if self.embedding:
                return json.loads(self.embedding)
            return None
            
        @embedding_vector.setter
        def embedding_vector(self, value):
            if value:
                self.embedding = json.dumps(value)
            else:
                self.embedding = None
    else:
        embedding = Column(Vector(1024), nullable=True)  # Adjustable dimension based on model

    # Embedding status tracking (reliability)
    embedding_status = Column(
        String(20),
        nullable=False,
        default=EmbeddingStatus.PENDING.value,
        index=True,
    )
    embedding_retry_count = Column(Integer, nullable=False, default=0)
    embedding_last_error = Column(Text, nullable=True)
    embedding_generated_at = Column(DateTime(timezone=True), nullable=True)

    # Audit fields
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="memories")
    conversation = relationship("Conversation")
    source_message = relationship("Message")
    memory_events = relationship("MemoryEvent", back_populates="memory", cascade="all, delete-orphan")

    # Indexes for retrieval optimization
    __table_args__ = (
        # Data validation constraints
        CheckConstraint('importance >= 0 AND importance <= 1', name='chk_importance_range'),
        CheckConstraint('confidence >= 0 AND confidence <= 1', name='chk_confidence_range'),
        CheckConstraint('decay_score >= 0 AND decay_score <= 1', name='chk_decay_score_range'),
        CheckConstraint('usage_count >= 0', name='chk_usage_count_positive'),
        
        # Base composite index
        Index('idx_memories_user_status', 'user_id', 'status'),
        
        # Retrieval optimized indexes (no redundant status column)
        Index('idx_memories_user_importance', 'user_id', 'status', 'importance', 'created_at'),
        Index('idx_memories_user_lastused', 'user_id', 'status', 'last_used_at', 'created_at'),
        Index('idx_memories_user_type', 'user_id', 'status', 'memory_type'),
        Index('idx_memories_user_category', 'user_id', 'status', 'category'),
        
        # Partial index for active/pinned memories only (most frequently accessed)
        Index(
            'idx_memories_active_pinned',
            'user_id', 'importance', 'last_used_at',
            postgresql_where="status IN ('ACTIVE', 'PINNED')"
        ),
        
        # Vector index will be added separately via migration
    )
