"""
utils/redisCache.py — Redis cache lifecycle and accessor for the Finance Service.

`lifespan` is an async context manager used as FastAPI's `lifespan` handler.
It initialises fastapi-cache with a Redis backend on startup and gracefully
closes the connection on shutdown. If Redis is unavailable the app continues
running without caching (errors are caught and logged, not re-raised).

`get_cache` returns the active FastAPICache backend, suitable for use as a
FastAPI dependency or for manual cache operations in controllers.

Required env var:
  REDIS_URL — Redis connection string, e.g. redis://localhost:6379
"""

from fastapi_cache.backends.redis import RedisBackend
from contextlib import asynccontextmanager
from redis import asyncio as aioredis
from fastapi_cache import FastAPICache
from fastapi import FastAPI
import os
import dotenv

dotenv.load_dotenv()

REDIS_URL = os.getenv("REDIS_URL")


@asynccontextmanager
async def lifespan(_: FastAPI):
    """
    FastAPI lifespan handler that manages the Redis cache connection.

    On startup: connects to Redis, initialises FastAPICache with a Redis backend.
    On shutdown: flushes the cache and closes the async Redis client.
    If the Redis connection fails, the app starts anyway (degraded, no caching).
    """
    redis_client = None

    try:
        redis_client = aioredis.from_url(REDIS_URL, encoding="utf-8", decode_responses=True)
        FastAPICache.init(RedisBackend(redis_client), prefix="fastapi-cache")
        print("✅ Redis cache initialized successfully!")
        yield

    except Exception as e:
        print(f"❌ Redis Connection Error: {e}")
        yield
    finally:
        try:
            await FastAPICache.clear()
            if redis_client:
                await redis_client.close()
                print("🔴 Redis connection closed!")
        except Exception as e:
            print(f"❌ Error while closing Redis: {e}")


def get_cache():
    """Return the active FastAPICache backend instance."""
    return FastAPICache.get_backend()
