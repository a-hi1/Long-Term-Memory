
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from ..models import MemoryType, MemoryCategory, MemoryStatus


class ContextPersona(BaseModel):
    """User persona context."""
    user_id: str
    name: Optional[str] = None
    bio: Optional[str] = None
    preferences: Optional[Dict[str, Any]] = None
    skills: Optional[List[str]] = None
    goals: Optional[List[str]] = None
    communication_style: Optional[str] = None
    work_style: Optional[str] = None


class ContextMemory(BaseModel):
    """Memory item in context."""
    id: str
    title: Optional[str]
    content: str
    memory_type: MemoryType
    category: MemoryCategory
    importance: float
    confidence: float
    status: MemoryStatus
    created_at: datetime
    source: Optional[str] = None


class ContextWorkingMemory(BaseModel):
    """Working memory (current task, project, goal)."""
    current_task: Optional[str] = None
    current_project: Optional[str] = None
    current_goal: Optional[str] = None
    recent_context: Optional[str] = None


class ContextConversation(BaseModel):
    """Recent conversation context."""
    role: str
    content: str
    created_at: datetime


class ContextDebugInfo(BaseModel):
    """Debug information for context builder."""
    total_tokens: int
    persona_tokens: int
    memories_tokens: int
    working_memory_tokens: int
    conversation_tokens: int
    num_memories: int
    num_conversation_messages: int
    truncation_details: Dict[str, Any] = Field(default_factory=dict)
    priority_order: List[str] = Field(default_factory=list)


class BuiltContext(BaseModel):
    """Fully assembled context."""
    persona: Optional[ContextPersona]
    relevant_memories: List[ContextMemory]
    working_memory: Optional[ContextWorkingMemory]
    recent_conversation: List[ContextConversation]
    current_input: str
    debug_info: ContextDebugInfo
    assembled_text: str
