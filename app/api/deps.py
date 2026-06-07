from collections.abc import AsyncGenerator

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.storage.database import get_db as _get_db

settings = get_settings()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async for session in _get_db():
        yield session


async def check_redis() -> None:
    redis = Redis.from_url(settings.redis_url)
    try:
        if not await redis.ping():
            raise RuntimeError("redis ping failed")
    finally:
        await redis.aclose()
