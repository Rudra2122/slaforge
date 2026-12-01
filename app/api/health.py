"""Liveness / startup / readiness.

V1 /health always returned {"status": "ok"} — even with Postgres and Redis down.
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter
from fastapi.responses import JSONResponse, Response
from sqlalchemy import text

from app import db as dbm
from app import redis_client
from app import runtime as rtm
from app.telemetry.metrics import render

router = APIRouter(tags=["health"])


@router.get("/health/live")
async def live():
    return {"status": "alive"}


@router.get("/health/startup")
async def startup():
    try:
        ok = rtm.get().started
    except RuntimeError:
        ok = False
    return JSONResponse({"started": ok}, status_code=200 if ok else 503)


async def _check_pg() -> str:
    async with dbm.engine.connect() as c:
        await c.execute(text("SELECT 1"))
    return "ok"


async def _check_redis() -> str:
    await redis_client.get_redis().ping()
    return "ok"


@router.get("/health/ready")
async def ready():
    checks: dict[str, str] = {}
    for name, fn in (("postgres", _check_pg), ("redis", _check_redis)):
        try:
            checks[name] = await asyncio.wait_for(fn(), timeout=1.0)
        except Exception as e:  # noqa: BLE001
            checks[name] = f"fail: {type(e).__name__}"
    try:
        rt = rtm.get()
        checks["draining"] = "yes" if rt.draining else "no"
        checks["breakers"] = ",".join(f"{m}={b.state.value}" for m, b in rt.breakers.items())
        healthy_backend = any(b.peek() for b in rt.breakers.values())
        started = rt.started
    except RuntimeError:
        healthy_backend, started = False, False
    ok = started and checks["postgres"] == "ok" and checks["redis"] == "ok" \
        and checks.get("draining") == "no" and healthy_backend
    return JSONResponse({"ready": ok, "checks": checks}, status_code=200 if ok else 503)


# legacy path kept for V1 tooling; now reflects readiness
@router.get("/health")
async def legacy_health():
    return await ready()


@router.get("/metrics")
async def metrics():
    body, ctype = render()
    return Response(body, media_type=ctype)
