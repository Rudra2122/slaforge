"""Async SQLAlchemy engine with a bounded pool.

V1 used sync psycopg2 inside async handlers (blocking the event loop) with
pool_size=20,max_overflow=40 per process: 4 workers could open 240 connections
against Postgres' default max_connections=100. That reproduced as
'FATAL: sorry, too many clients already' -> HTTP 500 (results/v1_failure_repro).
"""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings


class Base(DeclarativeBase):
    pass


def make_engine(url: str | None = None) -> AsyncEngine:
    return create_async_engine(
        url or settings.database_url,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout_s,
        # pre_ping=False: py-spy showed _async_ping at ~4% of worker CPU (an extra round trip
        # on every checkout, 2 per request). A dead pooled connection now fails one request
        # with a handled 503 (and completion retries) instead of taxing every request.
        pool_pre_ping=False,
        pool_recycle=1800,
        connect_args={
            "server_settings": {"statement_timeout": str(settings.db_statement_timeout_ms)},
            "timeout": 3,
        },
    )


engine: AsyncEngine = make_engine()
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


def rebind(url: str) -> None:
    """Used by tests to point the module-level engine at another database."""
    global engine, SessionLocal
    engine = make_engine(url)
    SessionLocal.configure(bind=engine)


async def check_connection_budget() -> dict:
    """Fail fast if configured pools can exceed Postgres max_connections."""
    async with engine.connect() as conn:
        max_conn = int((await conn.execute(text("SHOW max_connections"))).scalar_one())
    per_proc = settings.db_pool_size + settings.db_max_overflow
    # +1 process for the persistence worker
    needed = (settings.api_workers + 1) * per_proc + settings.db_connection_reserve
    return {"max_connections": max_conn, "configured_worst_case": needed, "ok": needed <= max_conn}
