from prometheus_client import (
    Counter, Histogram, Gauge,
    generate_latest, CONTENT_TYPE_LATEST
)
from fastapi import Request, Response
import time
from .logging import get_logger

logger = get_logger(__name__)

# Request metrics
REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status_code"]
)

REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration",
    ["method", "path"],
    buckets=[0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
)

# LLM metrics
LLM_CALL_COUNT = Counter(
    "llm_calls_total",
    "Total LLM calls",
    ["model", "success"]
)

LLM_DURATION = Histogram(
    "llm_call_duration_seconds",
    "LLM call duration",
    ["model"],
    buckets=[1.0, 2.0, 5.0, 10.0, 30.0, 60.0]
)

# Memory metrics
MEMORY_CREATED = Counter(
    "memory_created_total",
    "Total memories created",
    ["memory_type"]
)

MEMORY_RETRIEVED = Counter(
    "memory_retrieved_total",
    "Total memories retrieved",
    []
)

# Database metrics
DB_QUERY_COUNT = Counter(
    "db_queries_total",
    "Total database queries",
    ["operation"]
)

DB_DURATION = Histogram(
    "db_query_duration_seconds",
    "Database query duration",
    ["operation"]
)

# System metrics
ACTIVE_CONNECTIONS = Gauge(
    "active_connections",
    "Number of active connections"
)


async def metrics_middleware(request: Request, call_next):
    """Middleware to track request metrics."""
    start_time = time.time()
    
    try:
        response = await call_next(request)
        
        # Track metrics
        status_code = response.status_code
        path = request.url.path
        
        REQUEST_COUNT.labels(
            method=request.method,
            path=path,
            status_code=status_code
        ).inc()
        
        duration = time.time() - start_time
        REQUEST_DURATION.labels(
            method=request.method,
            path=path
        ).observe(duration)
        
        return response
    except Exception as e:
        # Track error metrics
        REQUEST_COUNT.labels(
            method=request.method,
            path=request.url.path,
            status_code=500
        ).inc()
        raise


async def metrics_endpoint():
    """Endpoint for Prometheus metrics."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


def track_llm_call(model: str, success: bool, duration: float):
    """Track LLM call metrics."""
    LLM_CALL_COUNT.labels(model=model, success=str(success).lower()).inc()
    LLM_DURATION.labels(model=model).observe(duration)


def track_memory_created(memory_type: str):
    """Track memory creation metrics."""
    MEMORY_CREATED.labels(memory_type=memory_type).inc()


def track_memory_retrieved():
    """Track memory retrieval metrics."""
    MEMORY_RETRIEVED.inc()


def track_db_query(operation: str, duration: float):
    """Track database query metrics."""
    DB_QUERY_COUNT.labels(operation=operation).inc()
    DB_DURATION.labels(operation=operation).observe(duration)
