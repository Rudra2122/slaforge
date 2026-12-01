"""API -> separate model-server processes (plan item 16)."""
import asyncio
import os
import subprocess
import sys
import time

import httpx
import pytest

from tests.conftest import infer, recon, scalar

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PORTS = {"small": 8291, "large": 8292}


@pytest.fixture(scope="module")
def model_servers():
    env = dict(os.environ, MODEL_SERVER_TEST_HOOKS="1", BACKEND_MODE="simulated", SMALL_SLOTS="2",
               LARGE_SLOTS="2", REALTIME_RESERVED_SLOTS="1")
    procs = [subprocess.Popen([sys.executable, "-m", "app.model_server", "--model", m, "--port", str(p)],
                              cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
             for m, p in PORTS.items()]
    for p in PORTS.values():
        for _ in range(100):
            try:
                if httpx.get(f"http://127.0.0.1:{p}/health", timeout=0.5).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.1)
    yield {m: f"http://127.0.0.1:{p}" for m, p in PORTS.items()}
    for p in procs:
        p.terminate()
        p.wait(10)


@pytest.fixture
async def remote_client(model_servers, monkeypatch):
    from app.config import settings
    from app.main import app
    monkeypatch.setattr(settings, "model_server_small_url", model_servers["small"])
    monkeypatch.setattr(settings, "model_server_large_url", model_servers["large"])
    for u in model_servers.values():
        httpx.post(f"{u}/_faults", json={"hang": False, "fail_next": 0, "delay_multiplier": 1.0})
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            yield c, model_servers


async def _tenant(c, tier="standard"):
    from tests.conftest import ADMIN
    r = await c.post("/admin/tenants", headers=ADMIN, json={"name": "x", "sla_tier": tier,
                                                            "requests_per_minute": 100000, "max_concurrent": 100})
    return r.json()["api_key"]


async def test_requests_served_by_model_server_and_model_loaded_once(remote_client):
    c, urls = remote_client
    key = await _tenant(c, "batch")
    before = httpx.get(f"{urls['small']}/stats").json()
    res = await asyncio.gather(*[infer(c, key) for _ in range(10)])
    assert all(r.status_code == 200 for r in res), [r.text for r in res]
    after = httpx.get(f"{urls['small']}/stats").json()
    assert after["loads"] == 1                      # weights loaded once per model, not per API worker
    assert after["completed"] - before["completed"] == 10
    assert after["inflight"] == 0
    assert (await recon())["ok"]


async def test_cancellation_propagates_to_model_server(remote_client):
    """Batch deadline is 600 s, so the server can't time it out itself: only the client
    cancel (propagated via POST /cancel) can stop the hung generation."""
    from app.api.inference import drain_background
    c, urls = remote_client
    key = await _tenant(c, "batch")
    httpx.post(f"{urls['small']}/_faults", json={"hang": True})
    before = httpx.get(f"{urls['small']}/stats").json()["cancelled"]
    t = asyncio.create_task(infer(c, key))
    for _ in range(100):
        await asyncio.sleep(0.02)
        if httpx.get(f"{urls['small']}/stats").json()["inflight"]:
            break
    t.cancel()
    await asyncio.gather(t, return_exceptions=True)
    await drain_background(5)
    for _ in range(100):
        s = httpx.get(f"{urls['small']}/stats").json()
        if s["cancelled"] > before and s["inflight"] == 0:
            break
        await asyncio.sleep(0.02)
    assert s["cancelled"] == before + 1 and s["inflight"] == 0, s
    assert await scalar("SELECT state FROM request_events") == "CANCELLED"
    assert (await recon())["ok"]


async def test_deadline_enforced_server_side(remote_client):
    c, urls = remote_client
    key = await _tenant(c, "realtime")
    httpx.post(f"{urls['small']}/_faults", json={"hang": True})
    httpx.post(f"{urls['large']}/_faults", json={"hang": True})
    r = await infer(c, key)
    assert r.status_code == 504
    for _ in range(50):
        s = [httpx.get(f"{u}/stats").json() for u in urls.values()]
        if all(x["inflight"] == 0 for x in s):
            break
        await asyncio.sleep(0.05)
    assert all(x["inflight"] == 0 for x in s), s   # hung generation was stopped, not leaked
    assert await scalar("SELECT state FROM request_events") == "TIMED_OUT"


async def test_server_side_scheduler_reserves_realtime_capacity(remote_client):
    """Server has 2 slots, 1 reserved for realtime. A batch flood must not block realtime."""
    c, urls = remote_client
    kb, kr = await _tenant(c, "batch"), await _tenant(c, "realtime")
    httpx.post(f"{urls['small']}/_faults", json={"delay_multiplier": 40.0})
    flood = [asyncio.create_task(infer(c, kb, max_tokens=64)) for _ in range(12)]
    await asyncio.sleep(0.2)
    t0 = time.perf_counter()
    httpx.post(f"{urls['small']}/_faults", json={"delay_multiplier": 1.0})
    r = await infer(c, kr, max_tokens=8)
    rt_ms = (time.perf_counter() - t0) * 1000
    assert r.status_code == 200 and rt_ms < 400, (r.status_code, rt_ms)
    await asyncio.gather(*flood, return_exceptions=True)


async def test_model_server_down_is_controlled(monkeypatch, make_tenant):
    import httpx as _h
    from app.config import settings
    from app.main import app
    monkeypatch.setattr(settings, "model_server_small_url", "http://127.0.0.1:8299")
    monkeypatch.setattr(settings, "model_server_large_url", "http://127.0.0.1:8298")
    async with app.router.lifespan_context(app):
        async with _h.AsyncClient(transport=_h.ASGITransport(app=app), base_url="http://t") as c:
            key = await _tenant(c, "batch")
            r = await infer(c, key)
            assert r.status_code == 502 and r.json()["detail"]["error"] == "backend_error"
    assert await scalar("SELECT state FROM request_events") == "FAILED"
    assert (await recon())["ok"]
