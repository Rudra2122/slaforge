"""Failure injection: every admitted request must still reach exactly one terminal state,
and money must reconcile."""
import asyncio

from sqlalchemy import text

from app import db as dbm
from app import redis_client
from app import runtime as rtm
from app.accounting import ledger
from app.workers.backends import FAULTS
from tests.conftest import infer, recon, scalar


async def states():
    async with dbm.SessionLocal() as s:
        return dict((await s.execute(text("SELECT state, count(*) FROM request_events GROUP BY state"))).all())


async def test_backend_failure_releases_budget_and_records_failed(client, make_tenant):
    tid, key = await make_tenant("batch")
    FAULTS["small"].fail_next = 1
    r = await infer(client, key)
    assert r.status_code == 502
    assert await states() == {"FAILED": 1}
    assert await scalar("SELECT reserved_micros FROM tenant_billing_periods WHERE tenant_id=:t", t=tid) == 0
    assert (await recon())["ok"]


async def test_breaker_opens_then_router_fails_over(client, make_tenant, monkeypatch):
    from app.routing.router import PREFERENCES
    _, key = await make_tenant("standard")
    rt = rtm.get()
    monkeypatch.setattr(rt.router, "prefs", PREFERENCES["quality_first"])
    FAULTS["large"].fail_rate = 1.0
    FAULTS["small"].fail_rate = 0.0
    # warm estimator so large looks feasible
    codes = [(await infer(client, key)).status_code for _ in range(12)]
    assert rt.breakers["large"].state.value == "open", codes
    r = await infer(client, key)
    assert r.status_code == 200 and r.json()["model_used"] == "small"
    assert r.json()["routing_reason"] == "backend_unhealthy"


async def test_both_backends_down_controlled_503(client, make_tenant):
    _, key = await make_tenant("batch")
    FAULTS["small"].fail_rate = 1.0
    for _ in range(6):
        await infer(client, key)
    r = await infer(client, key)
    assert r.status_code == 503 and r.json()["detail"]["error"] == "no_feasible_model"
    assert (await recon())["ok"]


async def test_hung_backend_times_out_and_stops(client, make_tenant):
    _, key = await make_tenant("realtime")
    FAULTS["small"].hang = FAULTS["large"].hang = True
    r = await infer(client, key)
    assert r.status_code == 504
    assert await states() == {"TIMED_OUT": 1}
    assert await scalar("SELECT count(*) FROM sla_breaches WHERE kind='timeout'") == 1
    assert (await recon())["ok"]


async def test_queue_full_rejects_and_releases(client, make_tenant, monkeypatch):
    _, key = await make_tenant("batch", max_concurrent=1000, rpm=100000)
    rt = rtm.get()
    s = rt.schedulers["small"]
    monkeypatch.setattr(s, "capacity", 1)
    FAULTS["small"].delay_multiplier = 300
    res = await asyncio.gather(*[infer(client, key) for _ in range(s.slots - s.reserved + 4)])
    codes = [r.status_code for r in res]
    assert 503 in codes
    st = await states()
    assert st.get("REJECTED", 0) >= 1 and "ADMITTED" not in st
    assert (await recon())["ok"]


async def test_redis_outage_fails_closed(client, make_tenant, monkeypatch):
    _, key = await make_tenant()
    await infer(client, key)  # auth cached... now Redis "dies"
    from app.admission.token_bucket import Admission
    bad = redis_client.make_redis("redis://127.0.0.1:6399/0")
    monkeypatch.setattr(rtm.get(), "admission", Admission(bad, 10))
    r = await infer(client, key)
    assert r.status_code == 503 and r.json()["detail"]["error"] == "admission_unavailable"
    assert await scalar("SELECT count(*) FROM request_events") == 1  # nothing admitted
    await bad.aclose()


async def test_postgres_outage_on_reserve_rejects(client, make_tenant, monkeypatch):
    _, key = await make_tenant()
    await infer(client, key)
    good = dbm.SessionLocal
    bad_engine = dbm.make_engine("postgresql+asyncpg://slaforge:slaforge@127.0.0.1:5499/x")
    from sqlalchemy.ext.asyncio import async_sessionmaker
    monkeypatch.setattr(dbm, "SessionLocal", async_sessionmaker(bad_engine, expire_on_commit=False))
    r = await infer(client, key)
    assert r.status_code == 503 and r.json()["detail"]["error"] == "ledger_unavailable"
    monkeypatch.setattr(dbm, "SessionLocal", good)
    await bad_engine.dispose()


async def test_postgres_outage_at_completion_not_billed_then_reconciled(client, make_tenant, monkeypatch):
    tid, key = await make_tenant("standard")
    calls = {"n": 0}
    orig = ledger.complete

    async def broken(*a, **k):
        calls["n"] += 1
        raise ConnectionError("postgres went away")
    monkeypatch.setattr(ledger, "complete", broken)
    from app.config import settings
    monkeypatch.setattr(settings, "reservation_grace_s", 0)
    r = await infer(client, key, idem="crashy")
    assert r.status_code == 503 and r.json()["detail"]["error"] == "completion_not_persisted"
    assert calls["n"] == 3  # bounded retries
    monkeypatch.setattr(ledger, "complete", orig)
    # reservation still held -> retry with same key says in progress, never double-runs
    assert (await infer(client, key, idem="crashy")).status_code == 409
    # lease expires (deadline 2 s + grace 0) -> reconciler releases, no charge
    async with dbm.engine.begin() as c:
        await c.execute(text("UPDATE budget_reservations SET expires_at = now() - interval '1 second'"))
    async with dbm.SessionLocal() as s:
        assert await ledger.reconcile_expired(s) == 1
    assert await states() == {"EXPIRED": 1}
    assert await scalar("SELECT count(*) FROM request_ledger") == 0
    assert (await recon())["ok"]


async def test_client_cancellation_is_terminal_cancelled(client, make_tenant):
    _, key = await make_tenant("batch")
    FAULTS["small"].hang = True
    t = asyncio.create_task(infer(client, key))
    for _ in range(200):  # cancel once the request is admitted
        await asyncio.sleep(0.005)
        if await scalar("SELECT count(*) FROM request_events"):
            break
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        pass
    for _ in range(100):
        if (await states()).get("CANCELLED"):
            break
        await asyncio.sleep(0.01)
    assert await states() == {"CANCELLED": 1}
    assert (await recon())["ok"]


async def test_cancel_at_any_point_never_leaves_request_nonterminal(client, make_tenant):
    """Cancel at many different points (before/during reserve, queue, exec, completion)."""
    from app.api.inference import drain_background
    _, key = await make_tenant("batch", max_concurrent=1000, rpm=100000)
    for delay in [0, 0.0005, 0.001, 0.002, 0.003, 0.005, 0.008, 0.012, 0.02, 0.03]:
        t = asyncio.create_task(infer(client, key))
        await asyncio.sleep(delay)
        t.cancel()
        await asyncio.gather(t, return_exceptions=True)
    await drain_background(5)
    st = await states()
    assert not ({"ADMITTED", "QUEUED", "RUNNING"} & set(st)), st
    assert (await recon())["ok"]


async def test_graceful_shutdown_cancels_queued_and_settles(make_tenant):
    import httpx
    from app.main import app
    from app.config import settings
    settings.shutdown_grace_s = 0.3
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            from tests.conftest import ADMIN
            d = (await c.post("/admin/tenants", headers=ADMIN, json={
                "name": "b", "sla_tier": "batch", "requests_per_minute": 10000, "max_concurrent": 100})).json()
            key = d["api_key"]
            FAULTS["small"].hang = True
            tasks = [asyncio.create_task(infer(c, key)) for _ in range(12)]
            await asyncio.sleep(0.3)
            rt = rtm.get()
            assert rt.schedulers["small"].depth() > 0
            ctx_tasks = tasks
    # lifespan exited: queued requests got SchedulerClosed -> CANCELLED; running ones still hang
    queued_cancelled = await scalar("SELECT count(*) FROM request_events WHERE state='CANCELLED'")
    assert queued_cancelled >= 1
    for t in ctx_tasks:
        t.cancel()
    await asyncio.gather(*ctx_tasks, return_exceptions=True)
    settings.shutdown_grace_s = 20.0
    await asyncio.sleep(0.2)
    st = await states()
    assert set(st) <= {"CANCELLED"}, st
    assert (await recon())["ok"]


async def test_readiness_reports_dependency_failure(client, monkeypatch):
    assert (await client.get("/health/ready")).status_code == 200
    bad = redis_client.make_redis("redis://127.0.0.1:6399/0")
    monkeypatch.setattr(redis_client, "redis", bad)
    r = await client.get("/health/ready")
    assert r.status_code == 503 and r.json()["checks"]["redis"].startswith("fail")
    assert (await client.get("/health/live")).status_code == 200


async def test_db_pool_exhaustion_is_503_not_500(client, make_tenant, monkeypatch):
    """Experiment A (300 rps) produced one HTTP 500: sqlalchemy.exc.TimeoutError from pool
    acquisition was not in the handled error set. Regression test."""
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from tests.conftest import TEST_DB
    _, key = await make_tenant()
    await infer(client, key)  # warm auth cache
    tiny = create_async_engine(TEST_DB, pool_size=1, max_overflow=0, pool_timeout=0.05)
    hog = await tiny.connect()  # exhaust the pool
    monkeypatch.setattr(dbm, "SessionLocal", async_sessionmaker(tiny, expire_on_commit=False))
    r = await infer(client, key)
    assert r.status_code == 503 and r.json()["detail"]["error"] == "ledger_unavailable"
    await hog.close()
    await tiny.dispose()


async def test_cold_start_does_not_trap_a_model(client, make_tenant, monkeypatch):
    """Experiment C regression: with always_large, every realtime request was rejected as
    'infeasible' because the cold-start estimate (400 ms) >= the 400 ms deadline, so the
    model never got a sample and stayed cold forever."""
    from app.config import RoutingPolicy
    monkeypatch.setattr(rtm.get().router, "policy", RoutingPolicy.ALWAYS_LARGE)
    _, key = await make_tenant("realtime")
    r = await infer(client, key)
    assert r.status_code == 200, r.text
    assert r.json()["model_used"] == "large"
