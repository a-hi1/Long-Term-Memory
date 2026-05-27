from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import os

from .database import engine, Base, init_vector_extension
from .api import chat_router, conversations_router, messages_router, retrieval_router, memories_router, lifecycle_router
from .core.logging import setup_logging, get_logger
from .config import validate_environment, get_settings
from .core.errors import (
    app_exception_handler,
    general_exception_handler,
    AppBaseError,
)
from .core.metrics import metrics_middleware, metrics_endpoint
from .workers.scheduler import start_scheduler, shutdown_scheduler
from .core.security import (
    limiter,
    rate_limit_exceeded_handler,
    secure_headers,
)
from slowapi.errors import RateLimitExceeded

# Initialize logging
setup_logging()
logger = get_logger(__name__)
settings = get_settings()

# Validate environment on startup
validate_environment()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup and shutdown."""
    logger.info(
        "Starting application",
        environment=settings.ENVIRONMENT,
        version="0.5.0"
    )
    
    # Initialize pgvector extension
    await init_vector_extension()
    
    # Create database tables
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables initialized successfully")
    except Exception as e:
        logger.exception("Database initialization failed", error=str(e))
        raise
    
    logger.info("Application started successfully")

    start_scheduler()

    yield

    shutdown_scheduler()
    logger.info("Application shutting down...")


app = FastAPI(
    title="Long-Term Memory AI Assistant API",
    description="API for the Long-Term Memory AI Assistant with persistent memory",
    version="0.5.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.ENVIRONMENT != "production" else None,
    redoc_url="/redoc" if settings.ENVIRONMENT != "production" else None,
)

# Security headers middleware
app.middleware("http")(secure_headers())

# Metrics middleware
app.middleware("http")(metrics_middleware)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

# Exception handlers
app.add_exception_handler(AppBaseError, app_exception_handler)
app.add_exception_handler(Exception, general_exception_handler)

# API routers
app.include_router(chat_router)
app.include_router(conversations_router)
app.include_router(messages_router)
app.include_router(retrieval_router)
app.include_router(memories_router)
app.include_router(lifecycle_router)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "environment": settings.ENVIRONMENT,
        "version": "0.5.0",
    }


@app.get("/ready")
async def readiness_check():
    """Readiness check endpoint for Kubernetes."""
    return {"status": "ready"}


@app.get("/metrics")
async def get_metrics():
    """Prometheus metrics endpoint."""
    return await metrics_endpoint()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        log_level=settings.LOG_LEVEL.lower(),
    )
