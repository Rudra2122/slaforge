"""Tenant management with an explicit authorization boundary.

V1: POST /tenants, GET /tenants/{id} and GET /tenants/{id}/usage had NO auth, and
the normal tenant response included the plaintext api_key — anyone who could
reach the API could create tenants or read any tenant's key by id.

V2:
  admin  (X-Admin-Key): create, view any, usage of any, rotate any, deactivate, revoke key
  tenant (X-API-Key):   view self, usage of self, rotate own key
  Tenants can never address another tenant id (no id in tenant-scoped routes).
  Keys are returned once (create/rotate) and stored only as HMAC digests.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text

from app import db as dbm
from app.accounting.ledger import month_bounds
from app.api.deps import err, require_admin, require_tenant
from app.auth.keys import digest, display_prefix, generate_key
from app.auth.service import Principal, invalidate_tenant
from app.schemas.api import KeyRotated, TenantCreate, TenantCreated, TenantView, micros_to_usd_str, usd_to_micros

admin = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])
me = APIRouter(prefix="/tenants/me", tags=["tenant"])

_VIEW = text("""SELECT id, name, sla_tier, requests_per_minute, burst, tokens_per_minute,
    max_tokens_per_request, max_concurrent, is_active, credential_version FROM tenants_v2 WHERE id=:t""")


async def _view(tenant_id: str) -> TenantView:
    async with dbm.SessionLocal() as s:
        r = (await s.execute(_VIEW, {"t": tenant_id})).mappings().first()
    if not r:
        raise err(404, "tenant_not_found")
    return TenantView(**r)


async def _usage(tenant_id: str) -> dict:
    today = date.today()
    async with dbm.SessionLocal() as s:
        p = (await s.execute(text("""SELECT id, period_start, period_end, budget_micros, settled_micros,
            reserved_micros FROM tenant_billing_periods WHERE tenant_id=:t AND period_start<=:d AND period_end>:d"""),
            {"t": tenant_id, "d": today})).mappings().first()
        stats = (await s.execute(text("""
            SELECT count(*) AS admitted,
                   count(*) FILTER (WHERE state='COMPLETED') AS completed,
                   count(*) FILTER (WHERE state IN ('FAILED','TIMED_OUT','CANCELLED','EXPIRED','REJECTED')) AS not_completed,
                   percentile_cont(0.95) WITHIN GROUP (ORDER BY e2e_ms) FILTER (WHERE state='COMPLETED') AS p95_e2e_ms,
                   (SELECT count(*) FROM sla_breaches b WHERE b.tenant_id=:t AND b.created_at >= :ps) AS deadline_breaches
            FROM request_events WHERE tenant_id=:t AND received_at >= :ps"""),
            {"t": tenant_id, "ps": datetime.combine(p["period_start"] if p else today.replace(day=1),
                                                    datetime.min.time(), tzinfo=timezone.utc)})).mappings().first()
    out = {"tenant_id": tenant_id, **{k: (float(v) if isinstance(v, float) else v) for k, v in stats.items()}}
    if p:
        out.update(period_start=str(p["period_start"]), period_end=str(p["period_end"]),
                   budget_usd=micros_to_usd_str(p["budget_micros"]),
                   settled_usd=micros_to_usd_str(p["settled_micros"]),
                   reserved_usd=micros_to_usd_str(p["reserved_micros"]),
                   available_usd=micros_to_usd_str(p["budget_micros"] - p["settled_micros"] - p["reserved_micros"]))
    return out


async def _rotate(tenant_id: str) -> KeyRotated:
    new_key = generate_key()
    kid = str(uuid.uuid4())
    async with dbm.SessionLocal() as s, s.begin():
        exists = (await s.execute(text("SELECT 1 FROM tenants_v2 WHERE id=:t FOR UPDATE"), {"t": tenant_id})).first()
        if not exists:
            raise err(404, "tenant_not_found")
        revoked = (await s.execute(text("""UPDATE api_keys SET revoked_at=now()
            WHERE tenant_id=:t AND revoked_at IS NULL RETURNING id"""), {"t": tenant_id})).scalars().all()
        await s.execute(text("INSERT INTO api_keys (id, tenant_id, key_digest, key_prefix) VALUES (:i,:t,:d,:p)"),
                        {"i": kid, "t": tenant_id, "d": digest(new_key), "p": display_prefix(new_key)})
        ver = (await s.execute(text("""UPDATE tenants_v2 SET credential_version = credential_version + 1,
            updated_at=now() WHERE id=:t RETURNING credential_version"""), {"t": tenant_id})).scalar_one()
    await invalidate_tenant(tenant_id, ver)  # after commit
    return KeyRotated(api_key=new_key, key_id=kid, revoked_key_ids=list(revoked))


# ── admin ─────────────────────────────────────────────────────────────────────
@admin.post("/tenants", response_model=TenantCreated, status_code=201)
async def create_tenant(body: TenantCreate):
    tid, kid, key = str(uuid.uuid4()), str(uuid.uuid4()), generate_key()
    try:
        budget = usd_to_micros(body.monthly_budget_usd)
    except ValueError as e:
        raise err(422, "invalid_budget", str(e))
    start, end = month_bounds(date.today())
    async with dbm.SessionLocal() as s, s.begin():
        await s.execute(text("""INSERT INTO tenants_v2 (id, name, sla_tier, requests_per_minute, burst,
            tokens_per_minute, max_tokens_per_request, max_concurrent)
            VALUES (:id,:n,:tier,:rpm,:b,:tpm,:mt,:mc)"""),
            {"id": tid, "n": body.name, "tier": body.sla_tier.value, "rpm": body.requests_per_minute,
             "b": body.burst or body.requests_per_minute, "tpm": body.tokens_per_minute,
             "mt": body.max_tokens_per_request, "mc": body.max_concurrent})
        await s.execute(text("INSERT INTO api_keys (id, tenant_id, key_digest, key_prefix) VALUES (:i,:t,:d,:p)"),
                        {"i": kid, "t": tid, "d": digest(key), "p": display_prefix(key)})
        await s.execute(text("""INSERT INTO tenant_billing_periods (tenant_id, period_start, period_end,
            budget_micros) VALUES (:t,:s,:e,:b)"""), {"t": tid, "s": start, "e": end, "b": budget})
    return TenantCreated(tenant=await _view(tid), api_key=key, key_id=kid)


@admin.get("/tenants/{tenant_id}", response_model=TenantView)
async def admin_get(tenant_id: str):
    return await _view(tenant_id)


@admin.get("/tenants/{tenant_id}/usage")
async def admin_usage(tenant_id: str):
    await _view(tenant_id)
    return await _usage(tenant_id)


@admin.post("/tenants/{tenant_id}/keys/rotate", response_model=KeyRotated)
async def admin_rotate(tenant_id: str):
    return await _rotate(tenant_id)


@admin.post("/tenants/{tenant_id}/deactivate", response_model=TenantView)
async def admin_deactivate(tenant_id: str):
    async with dbm.SessionLocal() as s, s.begin():
        ver = (await s.execute(text("""UPDATE tenants_v2 SET is_active=false, credential_version=credential_version+1,
            updated_at=now() WHERE id=:t RETURNING credential_version"""), {"t": tenant_id})).scalar_one_or_none()
        if ver is None:
            raise err(404, "tenant_not_found")
    await invalidate_tenant(tenant_id, ver)
    return await _view(tenant_id)


@admin.post("/keys/{key_id}/revoke")
async def admin_revoke_key(key_id: str):
    async with dbm.SessionLocal() as s, s.begin():
        t = (await s.execute(text("""UPDATE api_keys SET revoked_at=now() WHERE id=:k AND revoked_at IS NULL
            RETURNING tenant_id"""), {"k": key_id})).scalar_one_or_none()
        if t is None:
            raise err(404, "key_not_found_or_already_revoked")
        ver = (await s.execute(text("UPDATE tenants_v2 SET credential_version=credential_version+1 WHERE id=:t "
                                    "RETURNING credential_version"), {"t": t})).scalar_one()
    await invalidate_tenant(t, ver)
    return {"revoked": key_id}


@admin.get("/reconciliation")
async def admin_reconciliation():
    from app.accounting.ledger import reconciliation_report
    async with dbm.SessionLocal() as s:
        return await reconciliation_report(s)


# ── tenant-scoped ─────────────────────────────────────────────────────────────
@me.get("", response_model=TenantView)
async def me_get(p: Principal = Depends(require_tenant)):
    return await _view(p.tenant_id)


@me.get("/usage")
async def me_usage(p: Principal = Depends(require_tenant)):
    return await _usage(p.tenant_id)


@me.post("/keys/rotate", response_model=KeyRotated)
async def me_rotate(p: Principal = Depends(require_tenant)):
    return await _rotate(p.tenant_id)
