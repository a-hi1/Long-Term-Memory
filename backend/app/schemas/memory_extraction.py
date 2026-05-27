from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum


class ExtractedMemoryCandidate(BaseModel):
    """Candidate memory extracted from conversation."""
    content: str = Field(..., description="The actual memory content")
    title: str = Field(..., description="Concise title/summary of the memory")
    should_extract: bool = Field(..., description="Whether this should be saved as a memory")


class MemoryExtractionResponse(BaseModel):
    """Response from memory extraction."""
    memories: List[ExtractedMemoryCandidate] = Field(
        default_factory=list, 
        description="List of extracted memory candidates"
    )


class MemoryClassificationResponse(BaseModel):
    """Response from memory classification."""
    memory_type: str = Field(..., description="Classified memory type")
    category: str = Field(..., description="Classified memory category")


class MemoryImportanceResponse(BaseModel):
    """Response from importance scoring."""
    importance_score: float = Field(..., ge=0.0, le=1.0, description="Importance score (0-1)")
    confidence_score: float = Field(..., ge=0.0, le=1.0, description="Confidence score (0-1)")
    reasoning: str = Field(..., description="Brief explanation of scores")


class ConflictType(str, Enum):
    """Types of conflicts between memories."""
    CONTRADICTION = "CONTRADICTION"
    UPDATE = "UPDATE"
    REDUNDANT = "REDUNDANT"
    NONE = "NONE"


class ResolutionAction(str, Enum):
    """Actions to resolve conflicts."""
    REPLACE = "REPLACE"
    ARCHIVE_OLD = "ARCHIVE_OLD"
    KEEP_BOTH = "KEEP_BOTH"
    UPDATE_OLD = "UPDATE_OLD"


class MemoryConflictResponse(BaseModel):
    """Response from conflict detection."""
    has_conflict: bool = Field(..., description="Whether there is a conflict")
    conflicting_memory_id: Optional[str] = Field(None, description="ID of conflicting memory if any")
    conflict_type: ConflictType = Field(..., description="Type of conflict")
    resolution_action: ResolutionAction = Field(..., description="Recommended action to resolve")
    reasoning: str = Field(..., description="Explanation of conflict and resolution")
