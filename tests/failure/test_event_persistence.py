"""Outbox -> Redis Stream -> analytics: crash windows and recovery."""
import json

from sqlalchemy import text

from app import db as dbm
from app import redis_client
from app.config import settings
from app.persistence import worker as W
from tests.conftest import infer, scalar


async def _produce(client, make_tenant, n=5):
    _, key = await make_tenant("batch")
    for _ in range(n):
        assert (await infer(client, key)).status_code == 200


async def test_end_to_end_delivery(client, make_tenant):
    await _produce(client, make_tenant, 5)
    await W.ensure_group()
    assert await W.publish_outbox() == 5
    c = await W.consume_once("c1", block_ms=10)
    assert c["inserted"] == 5
    assert await scalar("SELECT count(*) FROM request_analytics") == 5
    assert await scalar("SELECT count(*) FROM outbox_events WHERE published_at IS NULL") == 0
    p = await redis_client.get_redis().xpending(settings.events_stream, settings.events_group)
    assert p["pending"] == 0


async def test_crash_after_commit_before_ack_replays_without_duplicates(client, make_tenant, monkeypatch):
    await _produce(client, make_tenant, 3)
    await W.ensure_group()
    await W.publish_outbox()
    r = redis_client.get_redis()

    async def crash_on_ack(*a, **k):
        raise RuntimeError("process killed before XACK")
    monkeypatch.setattr(r, "xack", crash_on_ack)
    try:
        await W.consume_once("dying", block_ms=10)
    except RuntimeError:
        pass
    monkeypatch.undo()
    assert await scalar("SELECT count(*) FROM request_analytics") == 3  # committed
    import asyncio
    await asyncio.sleep(0.06)  # > CONSUMER_CLAIM_IDLE_MS
    rec = await W.recover_pending("survivor")       # another consumer claims ownership
    assert rec["duplicate"] == 3 and rec["inserted"] == 0
    assert await scalar("SELECT count(*) FROM request_analytics") == 3
    assert (await r.xpending(settings.events_stream, settings.events_group))["pending"] == 0


async def test_db_failure_during_consume_leaves_events_pending(client, make_tenant, monkeypatch):
    await _produce(client, make_tenant, 2)
    await W.ensure_group()
    await W.publish_outbox()
    from sqlalchemy.ext.asyncio import async_sessionmaker
    bad = dbm.make_engine("postgresql+asyncpg://x:x@127.0.0.1:5499/x")
    good = dbm.SessionLocal
    monkeypatch.setattr(dbm, "SessionLocal", async_sessionmaker(bad))
    try:
        await W.consume_once("c", block_ms=10)
    except Exception:
        pass
    monkeypatch.setattr(dbm, "SessionLocal", good)
    await bad.dispose()
    p = await redis_client.get_redis().xpending(settings.events_stream, settings.events_group)
    assert p["pending"] == 2  # retained, not lost (V1 RPOP would have lost them)
    import asyncio
    await asyncio.sleep(0.06)
    await W.recover_pending("c2")
    assert await scalar("SELECT count(*) FROM request_analytics") == 2


async def test_publisher_crash_after_xadd_before_mark_is_deduplicated(client, make_tenant, monkeypatch):
    await _produce(client, make_tenant, 2)
    await W.ensure_group()
    r = redis_client.get_redis()
    # simulate: XADD succeeds, then crash before UPDATE published_at commits
    real_execute = None

    class Boom(Exception):
        pass
    orig_pipeline = r.pipeline

    def pipeline(*a, **k):
        p = orig_pipeline(*a, **k)
        orig_exec = p.execute

        async def execute():
            await orig_exec()
            raise Boom()
        p.execute = execute
        return p
    monkeypatch.setattr(r, "pipeline", pipeline)
    try:
        await W.publish_outbox()
    except Boom:
        pass
    monkeypatch.undo()
    assert await scalar("SELECT count(*) FROM outbox_events WHERE published_at IS NULL") == 2
    await W.publish_outbox()  # re-publishes => duplicates in stream
    assert await r.xlen(settings.events_stream) == 4
    c = await W.consume_once("c", block_ms=10)
    assert c["inserted"] == 2 and c["duplicate"] == 2
    assert await scalar("SELECT count(*) FROM request_analytics") == 2


async def test_malformed_event_quarantined(client):
    await W.ensure_group()
    r = redis_client.get_redis()
    await r.xadd(settings.events_stream, {"event_id": "bad-1", "payload": "{not json"})
    await r.xadd(settings.events_stream, {"event_id": "bad-2", "payload": json.dumps({"request_id": "x"})})
    c = await W.consume_once("c", block_ms=10)
    assert c["dead_letter"] == 2
    assert await scalar("SELECT count(*) FROM dead_letter_events") == 2
    assert (await r.xpending(settings.events_stream, settings.events_group))["pending"] == 0


async def test_poison_message_dead_lettered_after_max_deliveries(client, make_tenant, monkeypatch):
    await _produce(client, make_tenant, 1)
    await W.ensure_group()
    await W.publish_outbox()
    monkeypatch.setattr(settings, "consumer_max_deliveries", 2)

    async def always_fail(entries, consumer):
        raise RuntimeError("db constraint bug")
    monkeypatch.setattr(W, "apply_entries", always_fail)
    import asyncio
    try:
        await W.consume_once("c", block_ms=10)
    except RuntimeError:
        pass
    for _ in range(3):
        await asyncio.sleep(0.06)
        try:
            await W.recover_pending("c")
        except RuntimeError:
            pass
    assert await scalar("SELECT count(*) FROM dead_letter_events WHERE reason='max_deliveries_exceeded'") == 1


async def test_reconciler_in_worker_loop_expires_abandoned(client, make_tenant):
    # API process 'dies' after reserving: emulate by inserting via ledger directly
    from app.accounting import ledger
    from datetime import datetime, timezone
    tid, _ = await make_tenant()
    async with dbm.SessionLocal() as s:
        await ledger.reserve(s, request_id="abandoned", tenant_id=tid, amount_micros=10, tier="standard",
                             model="small", routing_reason="x", deadline_ms=1, idempotency_key=None,
                             payload_digest="h", received_at=datetime.now(timezone.utc), lease_seconds=-1)
    async with dbm.SessionLocal() as s:
        await ledger.reconcile_expired(s)
    assert await scalar("SELECT state FROM request_events WHERE request_id='abandoned'") == "EXPIRED"
    await W.ensure_group()
    await W.publish_outbox()
    c = await W.consume_once("c", block_ms=10)
    assert c["inserted"] == 1
    assert await scalar("SELECT outcome FROM request_analytics") == "EXPIRED"


async def test_worker_loop_reconciles_even_when_stream_reads_fail(client, make_tenant, monkeypatch):
    """Soak finding: a failing consume step starved the reconciler (single try-block, tick
    advanced only on success). Steps are now isolated and reconcile is time-based."""
    import asyncio
    from datetime import datetime, timezone
    from app.accounting import ledger
    tid, _ = await make_tenant()
    async with dbm.SessionLocal() as s:
        await ledger.reserve(s, request_id="orphan", tenant_id=tid, amount_micros=10, tier="standard",
                             model="small", routing_reason="x", deadline_ms=1, idempotency_key=None,
                             payload_digest="h", received_at=datetime.now(timezone.utc), lease_seconds=-1)

    async def broken(*a, **k):
        raise TimeoutError("Timeout reading from redis")
    monkeypatch.setattr(W, "consume_once", broken)
    monkeypatch.setattr(W.redis_client, "rebind_blocking", lambda ms: None)
    stop = asyncio.Event()
    task = asyncio.create_task(W.run(stop, block_ms=50, reconcile_every_s=0.05))
    for _ in range(100):
        await asyncio.sleep(0.05)
        if await scalar("SELECT state FROM request_events WHERE request_id='orphan'") == "EXPIRED":
            break
    stop.set()
    await asyncio.wait_for(task, 10)
    assert await scalar("SELECT state FROM request_events WHERE request_id='orphan'") == "EXPIRED"


async def test_blocking_read_socket_timeout_exceeds_block():
    from app import redis_client as rc
    old = rc.redis
    rc.rebind_blocking(500)
    assert rc.redis.connection_pool.connection_kwargs["socket_timeout"] > 0.5
    await rc.redis.aclose()
    rc.redis = old
