
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class PersonaPreferences(BaseModel):
    """Answer preferences for the user."""
    response_style: Optional[str] = None  # e.g., "concise", "detailed", "technical"
    tone: Optional[str] = None  # e.g., "formal", "casual", "friendly"
    detail_level: Optional[str] = None  # e.g., "high", "medium", "low"
    code_preference: Optional[str] = None  # e.g., "with comments", "minimal", "examples first"
    language: Optional[str] = None
    additional: Optional[Dict[str, Any]] = None


class PersonaTechnicalDirection(BaseModel):
    """Technical direction and interests."""
    primary_languages: Optional[List[str]] = None
    frameworks: Optional[List[str]] = None
    tools: Optional[List[str]] = None
    domains: Optional[List[str]] = None  # e.g., "AI", "web", "mobile"
    learning_focus: Optional[List[str]] = None
    career_focus: Optional[str] = None


class PersonaCurrentProject(BaseModel):
    """Current project context."""
    project_name: Optional[str] = None
    description: Optional[str] = None
    goals: Optional[List[str]] = None
    tech_stack: Optional[List[str]] = None
    current_tasks: Optional[List[str]] = None
    last_activity: Optional[datetime] = None


class PersonaLongTermGoals(BaseModel):
    """Long-term goals and aspirations."""
    career_goals: Optional[List[str]] = None
    learning_goals: Optional[List[str]] = None
    personal_goals: Optional[List[str]] = None
    timeframe: Optional[str] = None  # e.g., "3 months", "1 year", "5 years"


class PersonaWorkHabits(BaseModel):
    """Work habits and patterns."""
    work_hours: Optional[str] = None
    workflow: Optional[str] = None  # e.g., "agile", "sprint-based", "flow state"
    tool_usage: Optional[Dict[str, str]] = None  # e.g., {"editor": "VS Code", "git": "GitHub"}
    collaboration_style: Optional[str] = None
    focus_patterns: Optional[str] = None
    break_habits: Optional[str] = None


class PersonaActiveTasks(BaseModel):
    """Active tasks being worked on."""
    in_progress: Optional[List[Dict[str, Any]]] = None
    blocked: Optional[List[Dict[str, Any]]] = None
    upcoming: Optional[List[Dict[str, Any]]] = None
    recently_completed: Optional[List[Dict[str, Any]]] = None


class PersonaUpdate(BaseModel):
    """Data for updating a persona."""
    name: Optional[str] = None
    bio: Optional[str] = None
    preferences: Optional[PersonaPreferences] = None
    skills: Optional[List[str]] = None
    goals: Optional[PersonaLongTermGoals] = None
    communication_style: Optional[Dict[str, Any]] = None
    work_style: Optional[PersonaWorkHabits] = None
    technical_direction: Optional[PersonaTechnicalDirection] = None
    current_project: Optional[PersonaCurrentProject] = None
    active_tasks: Optional[PersonaActiveTasks] = None


class PersonaResponse(BaseModel):
    """Response with persona profile."""
    id: str
    user_id: str
    name: Optional[str] = None
    bio: Optional[str] = None
    preferences: Optional[PersonaPreferences] = None
    skills: Optional[List[str]] = None
    goals: Optional[PersonaLongTermGoals] = None
    communication_style: Optional[Dict[str, Any]] = None
    work_style: Optional[PersonaWorkHabits] = None
    technical_direction: Optional[PersonaTechnicalDirection] = None
    current_project: Optional[PersonaCurrentProject] = None
    active_tasks: Optional[PersonaActiveTasks] = None
    last_updated: datetime
    update_count: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ReflectionResult(BaseModel):
    """Result of a reflection process."""
    persona_updates: PersonaUpdate
    summary: str
    key_insights: List[str]
    confidence_score: float
    suggested_related_memories: Optional[List[str]] = None


class ContinuityCheck(BaseModel):
    """Result of continuity check."""
    has_active_project: bool
    has_in_progress_tasks: bool
    last_activity: Optional[datetime] = None
    suggested_continuation: Optional[str] = None
    context_summary: Optional[str] = None

