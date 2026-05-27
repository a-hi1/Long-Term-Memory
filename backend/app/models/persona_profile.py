from sqlalchemy import (
    Column, String, DateTime, ForeignKey, Text, Index, JSON, Boolean, Integer
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from ..database import Base


class PersonaProfile(Base):
    """User persona profile - automatically maintained based on memory analysis."""
    __tablename__ = "persona_profiles"

    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, unique=True, index=True)

    # Profile content
    name = Column(String, nullable=True)
    bio = Column(Text, nullable=True)
    preferences = Column(JSON, nullable=True)  # Structured preferences data
    skills = Column(JSON, nullable=True)  # List of skills
    goals = Column(JSON, nullable=True)  # Short and long term goals
    communication_style = Column(JSON, nullable=True)  # Preferred communication patterns
    work_style = Column(JSON, nullable=True)  # Work habits and patterns

    # Profile metadata
    last_updated = Column(DateTime(timezone=True), server_default=func.now())
    update_count = Column(Integer, nullable=False, default=0)
    is_active = Column(Boolean, nullable=False, default=True)

    # Audit fields
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="persona_profile")
