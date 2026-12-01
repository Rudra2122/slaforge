"""Authoritative accounting in PostgreSQL.

V1:  check_budget() compared a *stale* cost_used_usd (only updated by a 5 s background
     flush) against the budget and reserved nothing, so N concurrent requests all saw
     the same balance. Costs were INCRBYFLOAT'd into Redis inside `except: pass`,
     then GETDEL'd *before* the Postgres commit (crash => money lost).

V2 lifecycle (each step is one short transaction; no connection is held during
inference):
  reserve():  conditional UPDATE ... WHERE settled+reserved+amt <= budget  (row lock
              serialises same-tenant writers; Postgres re-evaluates WHERE after the
              lock wait), + reservation row + request_events row (ADMITTED)
  complete(): fenced on (non-terminal state, lease_token) and reservation ACTIVE;
              ledger insert (UNIQUE request_id), settle, release remainder,
              sla_breach (if any) and outbox event — all one commit
  fail():     terminal state + release + outbox, same fencing
  reconcile_expired(): abandoned reservations (worker died) are released and the
              request marked EXPIRED; bumping lease_token fences out a late writer.
Lock order, everywhere: request_events -> budget_reservations -> tenant_billing_periods.
(An earlier V2 draft locked the period first in reserve(); concurrent duplicate
idempotency keys then deadlocked against complete(). Found by
tests/integration/test_inference_api.py::test_concurrent_same_idempotency_key_single_charge.)
Hot path = 2 transactions (reserve, complete/fail). QUEUED/RUNNING are tracked in
memory and their timestamps written at completion; `mark()` exists for deployments
that want live RUNNING state in Postgres at the cost of a third transaction.
Invariant (CHECK constraint in the schema):  settled + reserved <= budget.
Settlement goes to the period the reservation was made in, even if the request
completes after the period boundary.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession


class BudgetExhausted(Exception):
    pass


class NoBillingPeriod(Exception):
    pass


class DuplicateIdempotencyKey(Exception):
    pass


class StaleCompletion(Exception):
    """Another actor (reconciler / shutdown) already finalised this request."""


def payload_hash(model_input: dict) -> str:
    return hashlib.sha256(json.dumps(model_input, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def month_bounds(d: date) -> tuple[date, date]:
    start = d.replace(day=1)
    end = date(start.year + (start.month == 12), start.month % 12 + 1, 1)
    return start, end


async def ensure_period(s: AsyncSession, tenant_id: str, today: date) -> None:
    """Roll over: create this month's period with the budget of the latest prior period."""
    start, end = month_bounds(today)
    await s.execute(text("""
        INSERT INTO tenant_billing_periods (tenant_id, period_start, period_end, budget_micros)
        SELECT CAST(:t AS varchar), :s, :e, budget_micros FROM tenant_billing_periods
        WHERE tenant_id = :t ORDER BY period_start DESC LIMIT 1
        ON CONFLICT (tenant_id, period_start) DO NOTHING"""), {"t": tenant_id, "s": start, "e": end})


@dataclass
class Admitted:
    request_id: str
    period_id: int
    amount_micros: int


async def reserve(s: AsyncSession, *, request_id: str, tenant_id: str, amount_micros: int,
                  tier: str, model: str, routing_reason: str, deadline_ms: int,
                  idempotency_key: str | None, payload_digest: str,
                  received_at: datetime, lease_seconds: float) -> Admitted:
    now = datetime.now(timezone.utc)
    today = now.date()
    q = text("""
        UPDATE tenant_billing_periods SET reserved_micros = reserved_micros + :amt
        WHERE tenant_id = :t AND period_start <= :d AND period_end > :d
          AND settled_micros + reserved_micros + :amt <= budget_micros
        RETURNING id""")
    try:
        async with s.begin():
            # LOCK ORDER (all txns): request_events -> budget_reservations -> tenant_billing_periods
            await s.execute(text("""
                INSERT INTO request_events (request_id, tenant_id, idempotency_key, payload_hash, tier, model,
                    routing_reason, state, deadline_ms, received_at, admitted_at)
                VALUES (:r, :t, :k, :h, :tier, :m, :rr, 'ADMITTED', :dl, :rcv, :adm)"""),
                {"r": request_id, "t": tenant_id, "k": idempotency_key, "h": payload_digest, "tier": tier,
                 "m": model, "rr": routing_reason, "dl": deadline_ms, "rcv": received_at, "adm": now})
            pid = (await s.execute(q, {"amt": amount_micros, "t": tenant_id, "d": today})).scalar_one_or_none()
            if pid is None:
                exists = (await s.execute(text(
                    "SELECT 1 FROM tenant_billing_periods WHERE tenant_id=:t AND period_start<=:d AND period_end>:d"),
                    {"t": tenant_id, "d": today})).scalar_one_or_none()
                if exists:
                    raise BudgetExhausted(tenant_id)
                await ensure_period(s, tenant_id, today)
                pid = (await s.execute(q, {"amt": amount_micros, "t": tenant_id, "d": today})).scalar_one_or_none()
                if pid is None:
                    has_any = (await s.execute(text(
                        "SELECT 1 FROM tenant_billing_periods WHERE tenant_id=:t LIMIT 1"),
                        {"t": tenant_id})).scalar_one_or_none()
                    raise BudgetExhausted(tenant_id) if has_any else NoBillingPeriod(tenant_id)
            await s.execute(text("""
                INSERT INTO budget_reservations (request_id, tenant_id, period_id, amount_micros, expires_at)
                VALUES (:r, :t, :p, :a, :x)"""),
                {"r": request_id, "t": tenant_id, "p": pid, "a": amount_micros,
                 "x": now + timedelta(seconds=lease_seconds)})
    except IntegrityError as e:
        if "uq_req_idem" in str(e.orig):
            raise DuplicateIdempotencyKey(idempotency_key) from e
        raise
    return Admitted(request_id, pid, amount_micros)


async def lookup_idempotent(s: AsyncSession, tenant_id: str, key: str):
    return (await s.execute(text("""
        SELECT request_id, state, payload_hash, response_json FROM request_events
        WHERE tenant_id = :t AND idempotency_key = :k"""), {"t": tenant_id, "k": key})).mappings().first()


async def mark(s: AsyncSession, request_id: str, src: str, dst: str, ts_col: str, ts: datetime) -> bool:
    async with s.begin():
        r = await s.execute(text(f"""
            UPDATE request_events SET state = :dst, {ts_col} = :ts
            WHERE request_id = :r AND state = :src"""), {"dst": dst, "ts": ts, "r": request_id, "src": src})
    return r.rowcount == 1


def _outbox(event_type: str, payload: dict) -> dict:
    return {"e": str(uuid.uuid4()), "ty": event_type, "p": json.dumps(payload, default=str)}


_OUTBOX_SQL = text("INSERT INTO outbox_events (event_id, event_type, payload) VALUES (:e, :ty, CAST(:p AS jsonb))")


async def complete(s: AsyncSession, *, request_id: str, tenant_id: str, tier: str, model: str,
                   lease_token: int, prompt_tokens: int, completion_tokens: int, actual_micros: int,
                   pricing_version: str, deadline_ms: int, e2e_ms: float, queue_ms: float | None,
                   exec_ms: float | None, queued_at, started_at, finished_at, response: dict) -> dict:
    now = datetime.now(timezone.utc)
    async with s.begin():
        upd = await s.execute(text("""
            UPDATE request_events SET state='COMPLETED', execution_started_at=:st, execution_completed_at=:fin,
                queued_at=:qa, persisted_at=:now, e2e_ms=:e2e, queue_ms=:q, exec_ms=:x, prompt_tokens=:pt,
                completion_tokens=:ct, pricing_version=:pv, response_json=CAST(:resp AS jsonb)
            WHERE request_id=:r AND state IN ('ADMITTED','QUEUED','RUNNING') AND lease_token=:lt"""),
            {"qa": queued_at, "st": started_at, "fin": finished_at, "now": now, "e2e": e2e_ms, "q": queue_ms, "x": exec_ms,
             "pt": prompt_tokens, "ct": completion_tokens, "pv": pricing_version,
             "resp": json.dumps(response), "r": request_id, "lt": lease_token})
        if upd.rowcount != 1:
            raise StaleCompletion(request_id)
        resv = (await s.execute(text("""
            UPDATE budget_reservations SET status='SETTLED', resolved_at=:now
            WHERE request_id=:r AND status='ACTIVE' RETURNING period_id, amount_micros"""),
            {"now": now, "r": request_id})).first()
        if resv is None:
            raise StaleCompletion(request_id)
        period_id, reserved = resv
        charge = min(actual_micros, reserved)
        overage = actual_micros - charge  # >0 only if a backend broke the max_tokens contract
        await s.execute(text("""
            INSERT INTO request_ledger (request_id, tenant_id, period_id, charge_micros, overage_micros,
                prompt_tokens, completion_tokens, model, pricing_version)
            VALUES (:r, :t, :p, :c, :o, :pt, :ct, :m, :pv)"""),
            {"r": request_id, "t": tenant_id, "p": period_id, "c": charge, "o": overage,
             "pt": prompt_tokens, "ct": completion_tokens, "m": model, "pv": pricing_version})
        await s.execute(text("""
            UPDATE tenant_billing_periods SET settled_micros = settled_micros + :c,
                reserved_micros = reserved_micros - :res WHERE id = :p"""),
            {"c": charge, "res": reserved, "p": period_id})
        await s.execute(text("UPDATE request_events SET charge_micros=:c WHERE request_id=:r"),
                        {"c": charge, "r": request_id})
        breached = deadline_ms is not None and e2e_ms > deadline_ms
        if breached:
            await s.execute(text("""
                INSERT INTO sla_breaches (request_id, tenant_id, tier, kind, deadline_ms, observed_ms)
                VALUES (:r, :t, :tier, 'deadline_miss', :d, :o) ON CONFLICT DO NOTHING"""),
                {"r": request_id, "t": tenant_id, "tier": tier, "d": deadline_ms, "o": e2e_ms})
        await s.execute(_OUTBOX_SQL, _outbox("request.terminal", {
            "request_id": request_id, "tenant_id": tenant_id, "tier": tier, "model": model,
            "outcome": "COMPLETED", "e2e_ms": e2e_ms, "queue_ms": queue_ms, "exec_ms": exec_ms,
            "prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens,
            "charge_micros": charge, "occurred_at": now.isoformat()}))
    return {"charge_micros": charge, "overage_micros": overage, "deadline_missed": breached}


async def fail(s: AsyncSession, *, request_id: str, tenant_id: str, tier: str, model: str | None,
               outcome: str, error_code: str, e2e_ms: float, deadline_ms: int | None,
               lease_token: int | None = None) -> bool:
    """Terminal non-success: release the reservation, no charge. Idempotent."""
    now = datetime.now(timezone.utc)
    async with s.begin():
        fence = "" if lease_token is None else " AND lease_token = :lt"
        upd = await s.execute(text(f"""
            UPDATE request_events SET state=:o, error_code=:ec, persisted_at=:now, e2e_ms=:e2e,
                charge_micros=0
            WHERE request_id=:r AND state IN ('ADMITTED','QUEUED','RUNNING'){fence}"""),
            {"o": outcome, "ec": error_code, "now": now, "e2e": e2e_ms, "r": request_id, "lt": lease_token})
        if upd.rowcount != 1:
            return False
        resv = (await s.execute(text("""
            UPDATE budget_reservations SET status='RELEASED', resolved_at=:now
            WHERE request_id=:r AND status='ACTIVE' RETURNING period_id, amount_micros"""),
            {"now": now, "r": request_id})).first()
        if resv:
            await s.execute(text(
                "UPDATE tenant_billing_periods SET reserved_micros = reserved_micros - :a WHERE id = :p"),
                {"a": resv[1], "p": resv[0]})
        if outcome in ("TIMED_OUT", "EXPIRED") and deadline_ms is not None:
            await s.execute(text("""
                INSERT INTO sla_breaches (request_id, tenant_id, tier, kind, deadline_ms, observed_ms)
                VALUES (:r, :t, :tier, :k, :d, :o) ON CONFLICT DO NOTHING"""),
                {"r": request_id, "t": tenant_id, "tier": tier,
                 "k": "timeout" if outcome == "TIMED_OUT" else "expired", "d": deadline_ms, "o": e2e_ms})
        await s.execute(_OUTBOX_SQL, _outbox("request.terminal", {
            "request_id": request_id, "tenant_id": tenant_id, "tier": tier, "model": model,
            "outcome": outcome, "error_code": error_code, "e2e_ms": e2e_ms, "charge_micros": 0,
            "occurred_at": now.isoformat()}))
    return True


async def reconcile_expired(s: AsyncSession, limit: int = 500) -> int:
    """Release reservations whose lease expired (owner crashed / hung). Bumps lease_token
    so a late completion from the old owner is fenced out (StaleCompletion).
    Follows the global lock order (request_events -> reservations -> periods); an
    earlier version locked reservations first and could deadlock with complete()."""
    now = datetime.now(timezone.utc)
    async with s.begin():
        cands = (await s.execute(text("""
            SELECT request_id FROM budget_reservations WHERE status='ACTIVE' AND expires_at < :now
            ORDER BY expires_at LIMIT :lim"""), {"now": now, "lim": limit})).scalars().all()
    n = 0
    for rid in cands:
        try:
            async with s.begin():
                ev = (await s.execute(text("""
                    UPDATE request_events SET state='EXPIRED', error_code='lease_expired', persisted_at=:now,
                        lease_token = lease_token + 1, charge_micros=0
                    WHERE request_id=:r AND state IN ('ADMITTED','QUEUED','RUNNING')
                    RETURNING tenant_id, tier, model, deadline_ms"""), {"now": now, "r": rid})).first()
                resv = (await s.execute(text("""
                    UPDATE budget_reservations SET status='RELEASED', resolved_at=:now
                    WHERE request_id=:r AND status='ACTIVE' AND expires_at < :now
                    RETURNING period_id, amount_micros, tenant_id"""), {"now": now, "r": rid})).first()
                if resv is None:
                    raise _Skip()  # owner finished first: roll back the event update too
                await s.execute(text(
                    "UPDATE tenant_billing_periods SET reserved_micros = reserved_micros - :a WHERE id = :p"),
                    {"a": resv.amount_micros, "p": resv.period_id})
                if ev:
                    await s.execute(_OUTBOX_SQL, _outbox("request.terminal", {
                        "request_id": rid, "tenant_id": ev.tenant_id, "tier": ev.tier, "model": ev.model,
                        "outcome": "EXPIRED", "error_code": "lease_expired", "charge_micros": 0,
                        "occurred_at": now.isoformat()}))
                n += 1
        except _Skip:
            continue
    return n


class _Skip(Exception):
    pass


async def reconciliation_report(s: AsyncSession) -> dict:
    """Independent cross-checks. Every number should be 0 / True in a healthy system."""
    q = {
        "period_settled_vs_ledger_mismatch": """
            SELECT count(*) FROM tenant_billing_periods p LEFT JOIN
              (SELECT period_id, sum(charge_micros) c FROM request_ledger GROUP BY period_id) l
              ON l.period_id = p.id
            WHERE p.settled_micros <> COALESCE(l.c,0)
              AND p.id IN (SELECT DISTINCT period_id FROM budget_reservations)""",
        "period_reserved_vs_active_mismatch": """
            SELECT count(*) FROM tenant_billing_periods p LEFT JOIN
              (SELECT period_id, sum(amount_micros) a FROM budget_reservations WHERE status='ACTIVE'
               GROUP BY period_id) r ON r.period_id = p.id
            WHERE p.reserved_micros <> COALESCE(r.a,0)""",
        "completed_without_ledger": """
            SELECT count(*) FROM request_events e LEFT JOIN request_ledger l USING (request_id)
            WHERE e.state='COMPLETED' AND l.request_id IS NULL""",
        "ledger_without_completed": """
            SELECT count(*) FROM request_ledger l LEFT JOIN request_events e USING (request_id)
            WHERE e.state IS DISTINCT FROM 'COMPLETED'""",
        "terminal_with_active_reservation": """
            SELECT count(*) FROM request_events e JOIN budget_reservations r USING (request_id)
            WHERE e.state IN ('COMPLETED','FAILED','TIMED_OUT','CANCELLED','EXPIRED','REJECTED')
              AND r.status='ACTIVE'""",
        "invariant_violations": """
            SELECT count(*) FROM tenant_billing_periods WHERE settled_micros + reserved_micros > budget_micros""",
        "ledger_overage_rows": "SELECT count(*) FROM request_ledger WHERE overage_micros > 0",
        "terminal_events_missing_outbox": """
            SELECT count(*) FROM request_events e
            WHERE e.state IN ('COMPLETED','FAILED','TIMED_OUT','CANCELLED','EXPIRED','REJECTED')
              AND NOT EXISTS (SELECT 1 FROM outbox_events o WHERE o.payload->>'request_id' = e.request_id)""",
    }
    out = {}
    for k, sql in q.items():
        out[k] = int((await s.execute(text(sql))).scalar_one())
    out["ledger_total_micros"] = int((await s.execute(text(
        "SELECT COALESCE(sum(charge_micros),0) FROM request_ledger"))).scalar_one())
    out["ok"] = all(v == 0 for k, v in out.items() if k not in ("ledger_total_micros",))
    return out
