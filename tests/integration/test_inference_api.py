"""End-to-end API behaviour through the real ASGI app, Postgres and Redis."""
import asyncio

from tests.conftest import infer, recon, scalar


async def test_success_path_is_measured_charged_and_reconciled(client, make_tenant):
    tid, key = await make_tenant("standard")
    r = await infer(client, key, "Explain neural networks in simple terms.", 32)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["backend_mode"] == "simulated"
    # latency is measured, not a hardcoded 5.0 / 15.0
    assert d["latency"]["exec_ms"] > 0 and d["latency"]["e2e_ms"] >= d["latency"]["exec_ms"]
    assert d["latency"]["exec_ms"] not in (5.0, 15.0)
    assert 1 <= d["completion_tokens"] <= 32
    assert isinstance(d["charge_micros"], int) and d["cost_usd"].count(".") == 1
    row = await scalar("SELECT state FROM request_events WHERE request_id=:r", r=d["request_id"])
    assert row == "COMPLETED"
    assert (await recon())["ok"]


async def test_every_tier_has_its_contract(client, make_tenant):
    for tier, dl in (("realtime", 400), ("standard", 2000), ("batch", 600000)):
        _, key = await make_tenant(tier)
        d = (await infer(client, key)).json()
        assert d["tier"] == tier and d["deadline_ms"] == dl


async def test_idempotent_retry_charges_once(client, make_tenant):
    tid, key = await make_tenant()
    a = await infer(client, key, "same", 16, idem="order-42")
    b = await infer(client, key, "same", 16, idem="order-42")
    assert a.status_code == b.status_code == 200
    assert b.headers.get("idempotent-replay") == "true"
    assert a.json()["request_id"] == b.json()["request_id"]
    assert await scalar("SELECT count(*) FROM request_ledger") == 1


async def test_idempotency_key_with_different_payload_rejected(client, make_tenant):
    _, key = await make_tenant()
    await infer(client, key, "one", 16, idem="k1")
    r = await infer(client, key, "two", 16, idem="k1")
    assert r.status_code == 422 and r.json()["detail"]["error"] == "idempotency_key_reused_with_different_payload"


async def test_idempotency_scoped_per_tenant(client, make_tenant):
    _, k1 = await make_tenant()
    _, k2 = await make_tenant()
    assert (await infer(client, k1, "p", 8, idem="shared")).status_code == 200
    r = await infer(client, k2, "p", 8, idem="shared")
    assert r.status_code == 200 and r.headers.get("idempotent-replay") is None


async def test_concurrent_same_idempotency_key_single_charge(client, make_tenant):
    _, key = await make_tenant(max_concurrent=50)
    res = await asyncio.gather(*[infer(client, key, "p", 8, idem="dup") for _ in range(10)])
    codes = sorted(r.status_code for r in res)
    assert codes.count(200) >= 1 and set(codes) <= {200, 409}
    assert await scalar("SELECT count(*) FROM request_ledger") == 1


async def test_budget_exhaustion_returns_402_and_never_overspends(client, make_tenant):
    tid, key = await make_tenant(budget="0.0001")  # 100 micro-dollars
    res = await asyncio.gather(*[infer(client, key, "x " * 50, 200) for _ in range(40)])
    codes = [r.status_code for r in res]
    assert 402 in codes
    settled = await scalar("SELECT settled_micros + reserved_micros FROM tenant_billing_periods WHERE tenant_id=:t", t=tid)
    assert settled <= 100
    assert (await recon())["ok"]


async def test_rate_limit_enforced_end_to_end(client, make_tenant):
    _, key = await make_tenant(rpm=5, burst=5)
    codes = [(await infer(client, key)).status_code for _ in range(8)]
    assert codes.count(200) == 5 and codes.count(429) == 3


async def test_tenant_concurrency_limit_end_to_end(client, make_tenant):
    from app.workers.backends import FAULTS
    FAULTS["small"].delay_multiplier = 400.0
    FAULTS["large"].delay_multiplier = 400.0
    _, key = await make_tenant("batch", max_concurrent=2)
    res = await asyncio.gather(*[infer(client, key) for _ in range(6)])
    codes = [r.status_code for r in res]
    assert codes.count(429) == 4, codes
    assert all(r.json()["detail"]["error"] == "limit_tenant_concurrency" for r in res if r.status_code == 429)


async def test_metrics_labels_are_bounded(client, make_tenant):
    tid, key = await make_tenant()
    await infer(client, key)
    body = (await client.get("/metrics")).text
    assert tid not in body and "tenant_id" not in body
    assert 'slaforge_e2e_latency_seconds_bucket{le="0.005"' in body.replace('outcome="COMPLETED",tier="standard",', '') \
        or "le=\"0.005\"" in body
