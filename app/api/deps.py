from __future__ import annotations

from fastapi import Header, HTTPException

from app.auth.keys import constant_time_equals, digest
from app.auth.service import AuthError, AuthUnavailable, Principal, authenticate
from app.config import settings
from app.telemetry.metrics import STAGE_LATENCY
from app.sla.deadline import now_ns


def err(status: int, code: str, detail: str = "", headers: dict | None = None, **extra) -> HTTPException:
    body = {"error": code}
    if detail:
        body["detail"] = detail
    body.update(extra)
    return HTTPException(status_code=status, detail=body, headers=headers)


async def require_tenant(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> Principal:
    if not x_api_key:
        raise err(401, "missing_api_key")
    t0 = now_ns()
    try:
        p = await authenticate(x_api_key)
    except AuthError as e:
        # identical response for unknown / revoked / expired / inactive: no oracle
        raise err(401, "invalid_api_key") from e
    except AuthUnavailable as e:
        raise err(503, "auth_unavailable", headers={"Retry-After": "1"}) from e
    finally:
        STAGE_LATENCY.labels("auth").observe((now_ns() - t0) / 1e9)
    return p


async def require_admin(x_admin_key: str | None = Header(default=None, alias="X-Admin-Key")) -> None:
    if not settings.admin_api_key:
        raise err(403, "admin_disabled")
    if not x_admin_key or not constant_time_equals(digest(x_admin_key), digest(settings.admin_api_key)):
        raise err(403, "forbidden")
