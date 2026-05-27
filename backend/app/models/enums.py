from enum import Enum


class MessageRole(str, Enum):
    """Role of a message in a conversation."""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class MemoryType(str, Enum):
    """Types of long-term memories."""
    FACT = "fact"
    PREFERENCE = "preference"
    EXPERIENCE = "experience"
    TASK = "task"
    GOAL = "goal"
    IDENTITY = "identity"
    RELATIONSHIP = "relationship"
    PROJECT_CONTEXT = "project_context"


class MemoryCategory(str, Enum):
    """Categories for organizing memories."""
    WORK = "work"
    PERSONAL = "personal"
    CODING = "coding"
    LEARNING = "learning"
    SOCIAL = "social"
    HEALTH = "health"
    FINANCE = "finance"
    OTHER = "other"


class MemoryStatus(str, Enum):
    """Status of a memory in its lifecycle."""
    ACTIVE = "active"
    ARCHIVED = "archived"
    FORGOTTEN = "forgotten"
    PINNED = "pinned"


class MemoryEventType(str, Enum):
    """Types of memory lifecycle events."""
    CREATED = "created"
    UPDATED = "updated"
    ACCESSED = "accessed"
    ARCHIVED = "archived"
    FORGOTTEN = "forgotten"
    PINNED = "pinned"
    UNPINNED = "unpinned"
    MERGED = "merged"


class TaskStatus(str, Enum):
    """Status of a task."""
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    DONE = "done"
    ARCHIVED = "archived"


class SummaryType(str, Enum):
    """Types of summaries."""
    CONVERSATION = "conversation"
    DAILY = "daily"
    WEEKLY = "weekly"
    PROJECT = "project"
    USER_PROFILE = "user_profile"


class EmbeddingStatus(str, Enum):
    """Status of embedding generation."""
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
