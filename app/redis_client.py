from __future__ import annotations

import redis.asyncio as aioredis

from app.config import settings


def make_redis(url: str | None = None) -> aioredis.Redis:
    # BlockingConnectionPool: when all connections are busy, callers WAIT (bounded by
    # `timeout`) instead of failing instantly with MaxConnectionsError. The default
    # pool raised under a 1000-call burst in tests/concurrency (found while testing).
    pool = aioredis.BlockingConnectionPool.from_url(
        url or settings.redis_url,
        decode_responses=True,
        max_connections=settings.redis_max_connections,
        timeout=settings.redis_socket_timeout_s * 4,
        socket_timeout=settings.redis_socket_timeout_s,
        socket_connect_timeout=settings.redis_socket_timeout_s,
        health_check_interval=15,
    )
    return aioredis.Redis(connection_pool=pool)


redis = make_redis()


def rebind(url: str) -> None:
    global redis
    redis = make_redis(url)


def get_redis() -> aioredis.Redis:
    return redis
