from pydantic_settings import BaseSettings
from pydantic import Field, field_validator
from functools import lru_cache
from typing import Optional
import os


class Settings(BaseSettings):
    # Core environment
    ENVIRONMENT: str = Field(default="development", pattern="^(development|staging|production)$")
    DEBUG: bool = False
    
    # Database settings
    DATABASE_URL: str
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 40
    DB_POOL_TIMEOUT: int = 30
    DB_POOL_RECYCLE: int = 3600
    DB_ECHO: bool = False
    
    # Supabase
    SUPABASE_URL: str
    SUPABASE_ANON_KEY: str
    SUPABASE_SERVICE_ROLE_KEY: str
    
    # AI/LLM
    ZHIPUAI_API_KEY: str
    LLM_MAX_RETRIES: int = 3
    LLM_RETRY_DELAY: float = 1.0
    LLM_TIMEOUT: int = 60
    
    # Embedding
    EMBEDDING_DIMENSION: int = 1024
    
    # Memory thresholds
    MIN_MEMORY_IMPORTANCE: float = 0.2
    MIN_MEMORY_CONFIDENCE: float = 0.3

    # Scheduler / Lifecycle
    SCHEDULER_ENABLED: bool = True
    DECAY_UPDATE_INTERVAL_HOURS: int = 6
    ARCHIVE_MAX_AGE_DAYS: int = 365
    FORGET_DECAY_THRESHOLD: float = 0.9

    # Persona event-driven update
    PERSONA_DEBOUNCE_SECONDS: int = 300
    PERSONA_HIGH_IMPORTANCE_THRESHOLD: float = 0.7

    # Memory Compression
    COMPRESSION_SIMILARITY_THRESHOLD: float = 0.7
    COMPRESSION_MIN_CLUSTER_SIZE: int = 2
    COMPRESSION_MAX_CLUSTER_SIZE: int = 10
    COMPRESSION_MIN_MEMORY_AGE_DAYS: int = 7
    COMPRESSION_MAX_MEMORIES_PER_RUN: int = 200
    COMPRESSION_ENABLED: bool = True

    # Embedding reliability
    EMBEDDING_MAX_RETRIES: int = 3
    EMBEDDING_RETRY_DELAY: float = 2.0
    EMBEDDING_REPAIR_BATCH_SIZE: int = 20
    EMBEDDING_REPAIR_INTERVAL_MINUTES: int = 30
    
    # Rate limiting
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_PER_MINUTE: int = 60
    RATE_LIMIT_PER_HOUR: int = 1000
    
    # Caching
    CACHE_ENABLED: bool = True
    CACHE_TTL: int = 3600
    REDIS_URL: Optional[str] = None
    
    # Observability
    SENTRY_DSN: Optional[str] = None
    ENABLE_METRICS: bool = True
    
    # Security
    CORS_ORIGINS: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    TRUSTED_PROXIES: list[str] = Field(default_factory=lambda: ["127.0.0.1"])
    
    # Logging
    LOG_LEVEL: str = Field(default="INFO", pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$")
    LOG_FORMAT: str = Field(default="json", pattern="^(json|console)$")
    
    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        if not v.startswith(("postgresql://", "postgres://", "sqlite://", "sqlite+aiosqlite://", "postgresql+asyncpg://")):
            raise ValueError("DATABASE_URL must be a PostgreSQL or SQLite connection string")
        return v
    
    @field_validator("CORS_ORIGINS", "TRUSTED_PROXIES", mode="before")
    @classmethod
    def validate_list_fields(cls, v):
        if isinstance(v, str):
            if not v:
                return []
            return [origin.strip() for origin in v.split(",")]
        return v
    
    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings():
    settings = Settings()
    
    # Validate required settings in production
    if settings.ENVIRONMENT == "production":
        required_settings = [
            "DATABASE_URL", "SUPABASE_URL", "SUPABASE_ANON_KEY",
            "SUPABASE_SERVICE_ROLE_KEY", "ZHIPUAI_API_KEY"
        ]
        missing = []
        for setting in required_settings:
            if not getattr(settings, setting):
                missing.append(setting)
        if missing:
            raise ValueError(f"Missing required settings in production: {', '.join(missing)}")
    
    return settings


def validate_environment():
    """Validate all required environment variables are present."""
    settings = get_settings()
    return settings
