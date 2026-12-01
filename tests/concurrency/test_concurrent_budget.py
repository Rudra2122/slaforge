"""Budget reservation correctness against REAL Postgres."""
import asyncio
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app import db as dbm
from app.accounting import ledger
from tests.conftest import recon, scalar


async def tenant_with_budget(budget_micros: int, period_start: date | None = None) -> str:
    tid = str(uuid.uuid4())
    start, end = ledger.month_bounds(period_start or date.today())
    async with dbm.SessionLocal() as s, s.begin():
        await s.execute(text("""INSERT INTO tenants_v2 (id,name,sla_tier,requests_per_minute,burst,
            max_tokens_per_request,max_concurrent) VALUES (:t,'x','standard',60,60,512,8)"""), {"t": tid})
        await s.execute(text("""INSERT INTO tenant_billing_periods (tenant_id,period_start,period_end,budget_micros)
            VALUES (:t,:s,:e,:b)"""), {"t": tid, "s": start, "e": end, "b": budget_micros})
    return tid


async def reserve(tid, amount, rid=None, lease_s=60.0, idem=None):
    rid = rid or str(uuid.uuid4())
    async with dbm.SessionLocal() as s:
        await ledger.reserve(s, request_id=rid, tenant_id=tid, amount_micros=amount, tier="standard",
                             model="small", routing_reason="within_deadline", deadline_ms=2000,
                             idempotency_key=idem, payload_digest="h", received_at=datetime.now(timezone.utc),
                             lease_seconds=lease_s)
    return rid


async def complete(tid, rid, actual, lease_token=1):
    async with dbm.SessionLocal() as s:
        return await ledger.complete(
            s, request_id=rid, tenant_id=tid, tier="standard", model="small", lease_token=lease_token,
            prompt_tokens=10, completion_tokens=10, actual_micros=actual, pricing_version="t",
            deadline_ms=2000, e2e_ms=5.0, queue_ms=0.1, exec_ms=4.0, queued_at=None, started_at=None,
            finished_at=None, response={})


async def test_concurrent_reservations_never_overspend():
    """Plan example: $1.00 budget, $0.10 max per request, 25 concurrent -> exactly 10 admitted."""
    tid = await tenant_with_budget(1_000_000)

    async def one():
        try:
            await reserve(tid, 100_000)
            return True
        except ledger.BudgetExhausted:
            return False

    res = await asyncio.gather(*[one() for _ in range(25)])
    assert res.count(True) == 10 and res.count(False) == 15
    assert await scalar("SELECT reserved_micros FROM tenant_billing_periods WHERE tenant_id=:t", t=tid) == 1_000_000
    assert (await recon())["invariant_violations"] == 0


async def test_settle_releases_unused_reservation():
    tid = await tenant_with_budget(1_000_000)
    rid = await reserve(tid, 100_000)
    r = await complete(tid, rid, 30_000)
    assert r["charge_micros"] == 30_000
    row = (await scalar("SELECT settled_micros || ',' || reserved_micros FROM tenant_billing_periods WHERE tenant_id=:t", t=tid))
    assert row == "30000,0"
    assert (await recon())["ok"]


async def test_duplicate_settlement_is_rejected_and_charged_once():
    tid = await tenant_with_budget(1_000_000)
    rid = await reserve(tid, 100_000)
    await complete(tid, rid, 30_000)
    with pytest.raises(ledger.StaleCompletion):
        await complete(tid, rid, 30_000)
    results = await asyncio.gather(*[complete(tid, rid, 30_000) for _ in range(5)], return_exceptions=True)
    assert all(isinstance(r, ledger.StaleCompletion) for r in results)
    assert await scalar("SELECT count(*) FROM request_ledger WHERE request_id=:r", r=rid) == 1
    assert await scalar("SELECT settled_micros FROM tenant_billing_periods WHERE tenant_id=:t", t=tid) == 30_000


async def test_concurrent_double_completion_race_charges_once():
    tid = await tenant_with_budget(1_000_000)
    rid = await reserve(tid, 100_000)
    res = await asyncio.gather(*[complete(tid, rid, 40_000) for _ in range(8)], return_exceptions=True)
    assert sum(1 for r in res if isinstance(r, dict)) == 1
    assert (await recon())["ok"]


async def test_actual_cost_exceeding_reservation_is_capped_and_flagged():
    tid = await tenant_with_budget(1_000_000)
    rid = await reserve(tid, 10_000)
    r = await complete(tid, rid, 25_000)
    assert r["charge_micros"] == 10_000 and r["overage_micros"] == 15_000
    rep = await recon()
    assert rep["invariant_violations"] == 0 and rep["ledger_overage_rows"] == 1  # surfaced, not hidden


async def test_abandoned_reservation_reconciled_and_late_completion_fenced():
    tid = await tenant_with_budget(1_000_000)
    rid = await reserve(tid, 100_000, lease_s=0.05)   # owner "crashes"
    await asyncio.sleep(0.1)
    async with dbm.SessionLocal() as s:
        assert await ledger.reconcile_expired(s) == 1
    assert await scalar("SELECT state FROM request_events WHERE request_id=:r", r=rid) == "EXPIRED"
    assert await scalar("SELECT reserved_micros FROM tenant_billing_periods WHERE tenant_id=:t", t=tid) == 0
    with pytest.raises(ledger.StaleCompletion):     # zombie worker wakes up
        await complete(tid, rid, 50_000)
    assert await scalar("SELECT count(*) FROM request_ledger") == 0
    assert (await recon())["ok"]


async def test_failure_releases_and_is_idempotent():
    tid = await tenant_with_budget(1_000_000)
    rid = await reserve(tid, 100_000)
    kw = dict(request_id=rid, tenant_id=tid, tier="standard", model="small", outcome="FAILED",
              error_code="x", e2e_ms=1.0, deadline_ms=2000)
    async with dbm.SessionLocal() as s:
        assert await ledger.fail(s, **kw)
    async with dbm.SessionLocal() as s:
        assert not await ledger.fail(s, **kw)
    assert await scalar("SELECT reserved_micros FROM tenant_billing_periods WHERE tenant_id=:t", t=tid) == 0
    assert (await recon())["ok"]


async def test_monthly_rollover_creates_new_period_with_same_budget():
    last_month = (date.today().replace(day=1) - timedelta(days=1))
    tid = await tenant_with_budget(500_000, period_start=last_month)
    await reserve(tid, 1000)  # no current period yet -> created on demand
    n = await scalar("SELECT count(*) FROM tenant_billing_periods WHERE tenant_id=:t", t=tid)
    b = await scalar("""SELECT budget_micros FROM tenant_billing_periods WHERE tenant_id=:t
                        ORDER BY period_start DESC LIMIT 1""", t=tid)
    assert n == 2 and b == 500_000


async def test_settlement_goes_to_reservation_period_across_boundary():
    tid = await tenant_with_budget(1_000_000)
    rid = await reserve(tid, 50_000)
    pid = await scalar("SELECT period_id FROM budget_reservations WHERE request_id=:r", r=rid)
    # simulate month rolling over while the request runs: a new period now exists and is current
    async with dbm.SessionLocal() as s, s.begin():
        await s.execute(text("UPDATE tenant_billing_periods SET period_start=period_start - interval '1 month', "
                             "period_end=period_start WHERE id=:p"), {"p": pid})
        await ledger.ensure_period(s, tid, date.today())
    await complete(tid, rid, 20_000)
    assert await scalar("SELECT period_id FROM request_ledger WHERE request_id=:r", r=rid) == pid
    assert (await recon())["ok"]


async def test_transaction_failure_leaves_no_partial_state(monkeypatch):
    """Corrupt the outbox payload so the LAST write of the completion statement fails
    after the earlier writes (event update, settle, ledger) have executed."""
    tid = await tenant_with_budget(1_000_000)
    rid = await reserve(tid, 100_000)
    orig = ledger._outbox
    monkeypatch.setattr(ledger, "_outbox", lambda *a, **k: {**orig(*a, **k), "p": "{not json"})
    with pytest.raises(Exception):
        await complete(tid, rid, 30_000)
    monkeypatch.setattr(ledger, "_outbox", orig)
    assert await scalar("SELECT count(*) FROM request_ledger") == 0
    assert await scalar("SELECT state FROM request_events WHERE request_id=:r", r=rid) == "ADMITTED"
    assert await scalar("SELECT settled_micros FROM tenant_billing_periods WHERE tenant_id=:t", t=tid) == 0
    assert await scalar("SELECT status FROM budget_reservations WHERE request_id=:r", r=rid) == "ACTIVE"
    await complete(tid, rid, 30_000)   # retry succeeds exactly once
    assert (await recon())["ok"]


async def test_db_check_constraint_is_last_line_of_defence():
    tid = await tenant_with_budget(1000)
    with pytest.raises(Exception):
        async with dbm.SessionLocal() as s, s.begin():
            await s.execute(text("UPDATE tenant_billing_periods SET settled_micros=2000 WHERE tenant_id=:t"),
                            {"t": tid})


async def test_duplicate_idempotency_key_race():
    tid = await tenant_with_budget(10_000_000)
    res = await asyncio.gather(*[reserve(tid, 100, idem="same") for _ in range(10)], return_exceptions=True)
    assert sum(1 for r in res if isinstance(r, str)) == 1
    assert all(isinstance(r, ledger.DuplicateIdempotencyKey) for r in res if not isinstance(r, str))
    assert await scalar("SELECT reserved_micros FROM tenant_billing_periods WHERE tenant_id=:t", t=tid) == 100
