"""OpenTelemetry tracing (plan item 28): span tree, tail sampling, trace<->request
correlation, and propagation into the persistence worker via the outbox."""
import pytest

from app.telemetry import tracing
from app.workers.backends import FAULTS
from tests.conftest import infer, scalar


@pytest.fixture
async def traced_client(monkeypatch):
    import httpx
    from app.main import app
    monkeypatch.setenv("OTEL_EXPORTER", "memory")
    monkeypatch.setenv("OTEL_SLOW_MS", "100000")
    monkeypatch.setenv("OTEL_SAMPLE_RATIO", "1.0")
    async with app.router.lifespan_context(app):
        tracing.MEMORY.clear()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            yield c
    monkeypatch.setenv("OTEL_EXPORTER", "none")
    tracing.init_tracing("reset")


async def _key(c, tier="batch"):
    from tests.conftest import ADMIN
    r = await c.post("/admin/tenants", headers=ADMIN, json={"name": "x", "sla_tier": tier})
    return r.json()["api_key"]


async def test_span_tree_and_request_correlation(traced_client):
    c = traced_client
    key = await _key(c)
    r = await infer(c, key, "secret prompt text", 8)
    assert r.status_code == 200
    spans = tracing.MEMORY.get_finished_spans()
    names = {s.name for s in spans}
    assert {"inference", "admission", "reserve", "queue", "exec", "complete"} <= names, names
    root = [s for s in spans if s.name == "inference"][0]
    ours = [s for s in spans if s.name in {"inference", "admission", "reserve", "queue", "exec", "complete"}]
    assert {s.context.trace_id for s in ours} == {root.context.trace_id}   # one trace per request
    assert root.attributes["request_id"] == r.json()["request_id"]
    tid = format(root.context.trace_id, "032x")
    assert await scalar("SELECT trace_id FROM request_events WHERE request_id=:r", r=r.json()["request_id"]) == tid
    # no prompt / key leakage into span attributes
    blob = str([dict(s.attributes) for s in spans])
    assert "secret prompt text" not in blob and key not in blob


async def test_tail_sampling_keeps_errors_drops_boring(traced_client, monkeypatch):
    c = traced_client
    monkeypatch.setenv("OTEL_SAMPLE_RATIO", "0.0")
    tracing.init_tracing("api")
    key = await _key(c)
    tracing.MEMORY.clear()
    assert (await infer(c, key)).status_code == 200          # fast + OK -> dropped
    assert not [s for s in tracing.MEMORY.get_finished_spans() if s.name == "inference"]
    FAULTS["small"].fail_next = 1
    assert (await infer(c, key)).status_code == 502          # error -> kept
    roots = [s for s in tracing.MEMORY.get_finished_spans() if s.name == "inference"]
    assert len(roots) == 1 and roots[0].status.status_code.name == "ERROR"
    assert roots[0].attributes["outcome.code"] == "backend_error"


async def test_trace_continues_into_persistence_worker(traced_client):
    from app.persistence import worker as W
    c = traced_client
    key = await _key(c)
    r = await infer(c, key)
    root = [s for s in tracing.MEMORY.get_finished_spans() if s.name == "inference"][0]
    await W.ensure_group()
    await W.publish_outbox()
    await W.consume_once("t", block_ms=10)
    persist = [s for s in tracing.MEMORY.get_finished_spans() if s.name == "persist.apply"]
    assert persist and persist[0].context.trace_id == root.context.trace_id
    assert persist[0].attributes["request_id"] == r.json()["request_id"]
