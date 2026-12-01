"""Token bucket + concurrency admission against REAL Redis (the plan's required table)."""
import asyncio
import uuid

import pytest

from app.admission.token_bucket import Admission, AdmissionUnavailable, Quota
from app.redis_client import make_redis
from tests.conftest import TEST_REDIS

S = 1_000_000  # microseconds


def q(rpm=60, burst=60, tpm=10**9, conc=10**6):
    return Quota(rpm, burst, tpm, conc)


async def admit(a, tenant, quota, now_us, tokens=1, lease=None):
    return await a.try_admit(tenant, quota, tokens, lease or str(uuid.uuid4()), 60_000, now_us=now_us)


@pytest.fixture
async def adm():
    r = make_redis(TEST_REDIS)
    yield Admission(r, global_limit=10**6)
    await r.aclose()


async def drain(a, tenant, quota, t):
    n = 0
    while (await admit(a, tenant, quota, t)).allowed:
        n += 1
    return n


async def test_full_bucket_enforces_burst(adm):
    assert await drain(adm, "t1", q(burst=60), 1000 * S) == 60


async def test_empty_bucket_rejects_with_retry_after(adm):
    await drain(adm, "t1", q(), 1000 * S)
    d = await admit(adm, "t1", q(), 1000 * S)
    assert not d.allowed and d.reason == "rate" and d.retry_after_s == 1


async def test_partial_refill_matches_plan_example(adm):
    """Plan simulator: capacity 60, 60/min, empty bucket, 20 s elapsed, 30 requests -> 20 admitted."""
    await drain(adm, "t1", q(), 1000 * S)
    t = 1020 * S
    results = [(await admit(adm, "t1", q(), t)).allowed for _ in range(30)]
    assert results.count(True) == 20 and results.count(False) == 10


async def test_rejected_requests_do_not_consume(adm):
    await drain(adm, "t1", q(), 1000 * S)
    for _ in range(500):
        await admit(adm, "t1", q(), 1000 * S)   # hammer while empty
    # 1 s later exactly 1 token must be available (V1 counted rejections into the window)
    assert (await admit(adm, "t1", q(), 1001 * S)).allowed
    assert not (await admit(adm, "t1", q(), 1001 * S)).allowed


async def test_independent_tenants(adm):
    await drain(adm, "a", q(), 1000 * S)
    assert (await admit(adm, "b", q(), 1000 * S)).allowed


async def test_clock_backwards_creates_no_tokens(adm):
    await drain(adm, "t1", q(), 1000 * S)
    assert not (await admit(adm, "t1", q(), 900 * S)).allowed    # 100 s backwards
    assert not (await admit(adm, "t1", q(), 1000 * S)).allowed   # back to "now": still empty
    assert (await admit(adm, "t1", q(), 1001 * S)).allowed       # only real elapsed time refills


async def test_concurrent_four_workers_no_excess_admission():
    """4 independent Redis clients (like 4 Gunicorn workers) racing for one bucket."""
    clients = [make_redis(TEST_REDIS) for _ in range(4)]
    adms = [Admission(c, 10**6) for c in clients]
    quota = q(rpm=1, burst=100)  # negligible refill during the test
    res = await asyncio.gather(*[adms[i % 4].try_admit("hot", quota, 1, str(uuid.uuid4()), 60_000)
                                 for i in range(1000)])
    assert sum(d.allowed for d in res) == 100
    for c in clients:
        await c.aclose()


async def test_token_workload_quota_atomic_with_rate(adm):
    quota = q(tpm=1000)
    assert (await admit(adm, "t", quota, 1000 * S, tokens=800)).allowed
    d = await admit(adm, "t", quota, 1000 * S, tokens=300)
    assert not d.allowed and d.reason == "tokens"
    # rejected on tokens must NOT have consumed a request-rate token either
    assert (await admit(adm, "t", q(rpm=60, burst=60, tpm=1000), 1000 * S, tokens=1)).request_tokens_left == 58
    d = await admit(adm, "t", quota, 1000 * S, tokens=5000)
    assert d.reason == "tokens_exceed_capacity"


async def test_concurrency_lease_limit_and_release(adm):
    quota = q(conc=2)
    a = await admit(adm, "t", quota, None, lease="L1")
    b = await admit(adm, "t", quota, None, lease="L2")
    c = await admit(adm, "t", quota, None, lease="L3")
    assert a.allowed and b.allowed and not c.allowed and c.reason == "tenant_concurrency"
    await adm.release("t", "L1")
    assert (await admit(adm, "t", quota, None, lease="L4")).allowed


async def test_global_concurrency_limit():
    r = make_redis(TEST_REDIS)
    a = Admission(r, global_limit=3)
    ok = [(await a.try_admit(f"t{i}", q(), 1, f"L{i}", 60_000)).allowed for i in range(5)]
    assert ok == [True, True, True, False, False]
    await r.aclose()


async def test_abandoned_lease_expires():
    r = make_redis(TEST_REDIS)
    a = Admission(r, 10**6)
    assert (await a.try_admit("t", q(conc=1), 1, "dead-worker", 100)).allowed
    assert not (await a.try_admit("t", q(conc=1), 1, "x", 100)).allowed
    await asyncio.sleep(0.15)
    assert (await a.try_admit("t", q(conc=1), 1, "y", 100)).allowed
    await r.aclose()


async def test_redis_unavailable_fails_closed():
    r = make_redis("redis://127.0.0.1:6399/0")  # nothing listening
    a = Admission(r, 10)
    with pytest.raises(AdmissionUnavailable):
        await a.try_admit("t", q(), 1, "x", 1000)
    await r.aclose()
