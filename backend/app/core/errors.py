from fastapi import Request, status
from fastapi.responses import JSONResponse
from typing import Any
from .logging import get_logger

logger = get_logger(__name__)


class AppBaseError(Exception):
    """Base exception class for application errors."""
    
    def __init__(self, message: str, code: str = "INTERNAL_ERROR", status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR):
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(message)


class NotFoundError(AppBaseError):
    """Resource not found error."""
    
    def __init__(self, message: str = "Resource not found", code: str = "NOT_FOUND"):
        super().__init__(message, code, status.HTTP_404_NOT_FOUND)


class ValidationError(AppBaseError):
    """Validation error."""
    
    def __init__(self, message: str = "Validation failed", code: str = "VALIDATION_ERROR"):
        super().__init__(message, code, status.HTTP_422_UNPROCESSABLE_ENTITY)


class AuthenticationError(AppBaseError):
    """Authentication error."""
    
    def __init__(self, message: str = "Authentication failed", code: str = "AUTHENTICATION_ERROR"):
        super().__init__(message, code, status.HTTP_401_UNAUTHORIZED)


class AuthorizationError(AppBaseError):
    """Authorization error."""
    
    def __init__(self, message: str = "Permission denied", code: str = "AUTHORIZATION_ERROR"):
        super().__init__(message, code, status.HTTP_403_FORBIDDEN)


class LLMServiceError(AppBaseError):
    """LLM service error."""
    
    def __init__(self, message: str = "LLM service error", code: str = "LLM_SERVICE_ERROR"):
        super().__init__(message, code, status.HTTP_503_SERVICE_UNAVAILABLE)


class MemoryExtractionError(AppBaseError):
    """Memory extraction error."""
    
    def __init__(self, message: str = "Memory extraction failed", code: str = "MEMORY_EXTRACTION_ERROR"):
        super().__init__(message, code, status.HTTP_500_INTERNAL_SERVER_ERROR)


class DatabaseError(AppBaseError):
    """Database error."""
    
    def __init__(self, message: str = "Database error", code: str = "DATABASE_ERROR"):
        super().__init__(message, code, status.HTTP_503_SERVICE_UNAVAILABLE)


async def app_exception_handler(request: Request, exc: AppBaseError):
    """Handle application-specific exceptions."""
    logger.error(
        "app_exception",
        error_code=exc.code,
        error_message=exc.message,
        path=request.url.path,
        method=request.method,
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
            }
        },
    )


async def general_exception_handler(request: Request, exc: Exception):
    """Handle all uncaught exceptions."""
    logger.exception(
        "unhandled_exception",
        path=request.url.path,
        method=request.method,
        error=str(exc),
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred. Please try again later.",
            }
        },
    )
