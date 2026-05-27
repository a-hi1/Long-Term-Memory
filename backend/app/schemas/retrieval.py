from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
from ..models import MemoryType, MemoryCategory, MemoryStatus


class MemorySearchRequest(BaseModel):
    query: str = Field(..., description="Search query text")
    user_id: str = Field(..., description="User ID to filter memories")
    top_k: int = Field(default=5, ge=1, le=20, description="Number of top memories to retrieve")
    filters: Optional[dict] = Field(default=None, description="Optional filters for categories, types, etc.")


class RetrievedMemoryScore(BaseModel):
    similarity: float = Field(..., ge=0, le=1, description="Semantic similarity score")
    importance: float = Field(..., ge=0, le=1, description="Memory importance score")
    decay: float = Field(..., ge=0, le=1, description="Time decay score")
    combined: float = Field(..., ge=0, le=1, description="Final combined score")


class RetrievedMemory(BaseModel):
    id: str
    user_id: str
    title: str
    content: str
    memory_type: MemoryType
    category: MemoryCategory
    status: MemoryStatus
    importance: float
    confidence: float
    usage_count: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    scores: Optional[RetrievedMemoryScore] = None
    
    class Config:
        from_attributes = True


class MemorySearchResponse(BaseModel):
    query: str
    total_found: int
    top_k: int
    retrieved: List[RetrievedMemory]
    retrieval_time_ms: float
    debug_info: Optional[dict] = None
