from __future__ import annotations

import redis.asyncio as aioredis

from app.config import settings


def make_redis(url: str | None = None) -> aioredis.Redis:
    return aioredis.from_url(
        url or settings.redis_url,
        decode_responses=True,
        max_connections=settings.redis_max_connections,
        socket_timeout=settings.redis_socket_timeout_s,
        socket_connect_timeout=settings.redis_socket_timeout_s,
        health_check_interval=15,
    )


redis = make_redis()


def rebind(url: str) -> None:
    global redis
    redis = make_redis(url)


def get_redis() -> aioredis.Redis:
    return redis
