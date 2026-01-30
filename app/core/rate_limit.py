from __future__ import annotations

from datetime import datetime, timezone

from fastapi import Header, HTTPException, status
import redis.asyncio as redis

from app.core.config import settings

_redis_client: redis.Redis | None = None


def get_redis_client() -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        if not settings.redis_url:
            raise RuntimeError("REDIS_URL is not set")
        _redis_client = redis.from_url(settings.redis_url, decode_responses=True)
    return _redis_client


async def rate_limit_dependency(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
    """
    Fixed-window rate limit per minute per API key.
    """
    if not settings.rate_limit_enabled:
        return

    if not x_api_key:
        # auth dependency should catch this earlier, but just in case
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing API key")

    r = get_redis_client()

    now = datetime.now(timezone.utc)
    window = now.strftime("%Y%m%d%H%M")  # minute window
    key = f"ratelimit:{x_api_key}:{window}"

    count = await r.incr(key)
    if count == 1:
        await r.expire(key, 70)  # کمی بیشتر از 60 ثانیه برای اطمینان

    if count > settings.rate_limit_per_minute:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
        )
