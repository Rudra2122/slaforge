"""SLAForge V2 API process.

V1 ran Base.metadata.create_all() at import time in every Gunicorn worker (races
on an empty DB: CREATE TYPE slatier UniqueViolation -> workers fail to boot) and
started an unmanaged background flusher per worker with no shutdown path.
V2: schema only via Alembic; startup verifies dependencies and schema version;
shutdown drains. Background persistence lives in a separate process
(python -m app.persistence).
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app import db as dbm
from app import redis_client
from app import runtime as rtm
from app.api import analytics, health, inference, tenants
from app.config import settings
from app.telemetry import metrics as M
from app.telemetry.logging import log, setup

logger = logging.getLogger("slaforge")
EXPECTED_SCHEMA = "0004_scale"


async def _loop_lag_monitor():
    loop = asyncio.get_running_loop()
    while True:
        t = loop.time()
        await asyncio.sleep(0.25)
        M.EVENT_LOOP_LAG.observe(max(0.0, loop.time() - t - 0.25))


async def _startup_checks() -> None:
    async with dbm.engine.connect() as c:
        ver = (await c.execute(text("SELECT version_num FROM alembic_version"))).scalar_one_or_none()
    if ver != EXPECTED_SCHEMA:
        raise RuntimeError(f"schema version {ver!r} != {EXPECTED_SCHEMA!r}; run `alembic upgrade head`")
    budget = await dbm.check_connection_budget()
    if not budget["ok"]:
        raise RuntimeError(f"DB pool budget {budget['configured_worst_case']} exceeds "
                           f"max_connections {budget['max_connections']}; lower DB_POOL_SIZE or workers")
    await redis_client.get_redis().ping()


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup(settings.log_level)
    from app.telemetry.tracing import init_tracing
    init_tracing("slaforge-api")
    await _startup_checks()
    rt = rtm.build(redis_client.get_redis())
    rt.background.append(asyncio.create_task(_loop_lag_monitor()))
    from app.telemetry.resources import ResourceSampler
    rt.background.append(asyncio.create_task(ResourceSampler("api", engine=dbm.engine).run()))
    rt.started = True
    log(logger, logging.INFO, "started", backend_mode=settings.backend_mode.value,
        routing=settings.routing_policy.value)
    try:
        yield
    finally:
        rt.draining = True
        M.DRAINING.set(1)
        loop = asyncio.get_running_loop()
        end = loop.time() + settings.shutdown_grace_s
        while rt.inflight and loop.time() < end:
            await asyncio.sleep(0.05)
        cancelled = sum(s.close() for s in rt.schedulers.values())
        # give cancelled waiters a moment to write their terminal state
        end2 = loop.time() + 2.0
        while rt.inflight and loop.time() < end2:
            await asyncio.sleep(0.05)
        from app.api.inference import drain_background
        await drain_background(5.0)  # terminal writes spawned by cancelled requests
        for t in rt.background:
            t.cancel()
        log(logger, logging.INFO, "shutdown", queued_cancelled=cancelled, inflight_left=rt.inflight)
        await dbm.engine.dispose()
        r = redis_client.get_redis()
        await r.aclose()
        await r.connection_pool.disconnect()


app = FastAPI(title="SLAForge", version="2.0.0", lifespan=lifespan,
              description="Multi-tenant inference gateway with deadline-aware admission and durable accounting")


class BodyLimitMiddleware:
    """Pure ASGI (not BaseHTTPMiddleware): no extra task group per request. py-spy showed
    the @app.middleware("http") version on every request's stack."""

    def __init__(self, app, max_bytes: int):
        self.app, self.max = app, max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in ("POST", "PUT", "PATCH"):
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers") or [])
        cl = headers.get(b"content-length")
        if cl is not None:
            try:
                too_big = int(cl) > self.max
            except ValueError:
                return await _reject(send, 400, "bad_content_length")
            if too_big:
                return await _reject(send, 413, "body_too_large")
            return await self.app(scope, receive, send)
        seen = 0

        async def limited_receive():
            nonlocal seen
            msg = await receive()
            if msg["type"] == "http.request":
                seen += len(msg.get("body", b""))
                if seen > self.max:
                    raise _TooLarge()
            return msg
        try:
            return await self.app(scope, limited_receive, send)
        except _TooLarge:
            return await _reject(send, 413, "body_too_large")


class _TooLarge(Exception):
    pass


async def _reject(send, status: int, code: str):
    import json as _json
    body = _json.dumps({"detail": {"error": code}}).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})


app.add_middleware(BodyLimitMiddleware, max_bytes=settings.max_body_bytes)


@app.exception_handler(RequestValidationError)
async def _validation(request: Request, exc: RequestValidationError):
    errs = [{"loc": list(e.get("loc", [])), "msg": e.get("msg"), "type": e.get("type")} for e in exc.errors()]
    return JSONResponse({"detail": {"error": "invalid_request", "errors": errs}}, status_code=422)


@app.exception_handler(Exception)
async def _unhandled(request: Request, exc: Exception):
    log(logger, logging.ERROR, "unhandled", path=request.url.path, error=f"{type(exc).__name__}: {exc}")
    return JSONResponse({"detail": {"error": "internal_error"}}, status_code=500)


app.include_router(health.router)
app.include_router(inference.router)
app.include_router(tenants.admin)
app.include_router(tenants.me)
app.include_router(analytics.router)
app.include_router(analytics.console)
