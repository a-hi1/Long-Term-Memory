import asyncio
import functools
import random
from typing import Callable, Type, Tuple
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
)
import httpx
from .logging import get_logger

logger = get_logger(__name__)


def llm_retry(max_retries: int = 3, base_delay: float = 1.0):
    """
    Decorator for retrying LLM calls with exponential backoff.
    
    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Base delay in seconds for exponential backoff
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        @retry(
            stop=stop_after_attempt(max_retries),
            wait=wait_exponential(multiplier=1, min=base_delay, max=10),
            retry=retry_if_exception_type((
                httpx.HTTPError,
                httpx.TimeoutException,
                httpx.ConnectError,
                asyncio.TimeoutError,
            )),
            before_sleep=before_sleep_log(logger, logger.warning),
        )
        async def wrapper(*args, **kwargs):
            return await func(*args, **kwargs)
        return wrapper
    return decorator


def database_retry(max_retries: int = 3, base_delay: float = 0.5):
    """
    Decorator for retrying database operations.
    
    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Base delay in seconds
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        @retry(
            stop=stop_after_attempt(max_retries),
            wait=wait_exponential(multiplier=1, min=base_delay, max=5),
            before_sleep=before_sleep_log(logger, logger.warning),
        )
        async def wrapper(*args, **kwargs):
            return await func(*args, **kwargs)
        return wrapper
    return decorator
