from aiocache import Cache, cached
from aiocache.serializers import PickleSerializer
from typing import Optional, Any
from functools import wraps
import hashlib
import json
from ..config import get_settings
from .logging import get_logger

logger = get_logger(__name__)
settings = get_settings()

# Initialize cache
cache = Cache(Cache.MEMORY)

if settings.REDIS_URL and settings.CACHE_ENABLED:
    try:
        cache = Cache(Cache.REDIS, endpoint=settings.REDIS_URL)
        logger.info("Using Redis cache")
    except Exception as e:
        logger.warning("Failed to initialize Redis cache, using memory cache", error=str(e))


def get_cache_key(*args, **kwargs) -> str:
    """Generate a unique cache key from function arguments."""
    key_parts = [str(arg) for arg in args]
    key_parts.extend([f"{k}={v}" for k, v in sorted(kwargs.items())])
    key_str = "|".join(key_parts)
    return hashlib.md5(key_str.encode()).hexdigest()


def cache_result(ttl: Optional[int] = None, namespace: str = "default"):
    """
    Decorator to cache function results.
    
    Args:
        ttl: Time to live in seconds
        namespace: Cache namespace
    """
    if ttl is None:
        ttl = settings.CACHE_TTL
    
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            if not settings.CACHE_ENABLED:
                return await func(*args, **kwargs)
            
            cache_key = f"{namespace}:{func.__name__}:{get_cache_key(*args, **kwargs)}"
            
            try:
                cached_value = await cache.get(cache_key)
                if cached_value is not None:
                    logger.debug("Cache hit", key=cache_key, function=func.__name__)
                    return cached_value
            except Exception as e:
                logger.warning("Cache read error", error=str(e))
            
            result = await func(*args, **kwargs)
            
            try:
                await cache.set(cache_key, result, ttl=ttl)
                logger.debug("Cache set", key=cache_key, function=func.__name__)
            except Exception as e:
                logger.warning("Cache write error", error=str(e))
            
            return result
        return wrapper
    return decorator


async def invalidate_cache_pattern(pattern: str):
    """Invalidate cache keys matching a pattern."""
    if isinstance(cache, Cache) and cache.__class__.__name__ == "RedisCache":
        try:
            keys = await cache.raw("keys", pattern)
            if keys:
                await cache.delete_many(keys)
                logger.info("Invalidated cache keys", pattern=pattern, count=len(keys))
        except Exception as e:
            logger.warning("Failed to invalidate cache pattern", pattern=pattern, error=str(e))


async def clear_cache():
    """Clear all cache."""
    try:
        await cache.clear()
        logger.info("Cache cleared")
    except Exception as e:
        logger.error("Failed to clear cache", error=str(e))
