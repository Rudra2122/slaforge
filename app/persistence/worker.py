"""Dedicated persistence process: outbox publisher + stream consumer + reconciler.

V1 ran a flush loop inside EVERY API worker:
    item = await redis.rpop("log_buffer")   # destructive read
    ... db.bulk_insert_mappings(...); db.commit()
A crash between RPOP and COMMIT lost the record permanently; cost accumulators were
GETDEL'd before the commit (money lost on crash), and KEYS cost_accum:* scanned the
whole keyspace.

V2 delivery path (at-least-once + idempotent apply; NOT "exactly once"):
  API txn:  request_events + ledger + outbox_events     (one Postgres commit)
  publisher: SELECT unpublished outbox ... FOR UPDATE SKIP LOCKED
             -> XADD stream (field event_id) -> mark published   [crash after XADD,
             before mark => duplicate XADD; consumer dedups on event_id]
  consumer:  XREADGROUP -> INSERT request_analytics ON CONFLICT (event_id) DO NOTHING
             -> COMMIT -> XACK                           [crash before XACK => redelivered,
             duplicate insert is a no-op]
  recovery:  XAUTOCLAIM entries idle > claim_idle_ms (dead consumer) ; entries delivered
             > max_deliveries or malformed => dead_letter_events + XACK
  reconciler: expire abandoned budget reservations (API worker crashed mid-request)
Redis Streams is the analytics transport only. Money is never sourced from Redis.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import signal
import socket
from datetime import datetime

from redis.exceptions import RedisError, ResponseError
from sqlalchemy import text

from app import db as dbm
from app import redis_client
from app.accounting.ledger import reconcile_expired
from app.config import settings
from app.telemetry import metrics as M
from app.telemetry.logging import log, setup

logger = logging.getLogger("slaforge.persistence")
REQUIRED = ("request_id", "tenant_id", "tier", "outcome", "occurred_at")


class Malformed(Exception):
    pass


async def publish_outbox(batch: int = 500) -> int:
    r = redis_client.get_redis()
    async with dbm.SessionLocal() as s, s.begin():
        rows = (await s.execute(text("""
            SELECT id, event_id, event_type, payload FROM outbox_events
            WHERE published_at IS NULL ORDER BY id LIMIT :n FOR UPDATE SKIP LOCKED"""), {"n": batch})).all()
        if not rows:
            return 0
        pipe = r.pipeline(transaction=False)
        for row in rows:
            pipe.xadd(settings.events_stream,
                      {"event_id": row.event_id, "type": row.event_type, "payload": json.dumps(row.payload)},
                      maxlen=settings.events_stream_maxlen, approximate=True)
        await pipe.execute()  # if this raises, txn rolls back => rows stay unpublished
        await s.execute(text("UPDATE outbox_events SET published_at = now() WHERE id = ANY(:ids)"),
                        {"ids": [row.id for row in rows]})
    return len(rows)


def _parse(fields: dict) -> dict:
    try:
        eid = fields["event_id"]
        p = json.loads(fields["payload"])
    except (KeyError, json.JSONDecodeError, TypeError) as e:
        raise Malformed(f"unparseable: {type(e).__name__}") from e
    missing = [k for k in REQUIRED if p.get(k) in (None, "")]
    if missing:
        raise Malformed(f"missing fields {missing}")
    try:
        occurred = datetime.fromisoformat(p["occurred_at"])
    except ValueError as e:
        raise Malformed("bad occurred_at") from e
    return {"e": eid, "r": p["request_id"], "t": p["tenant_id"], "tier": p["tier"], "m": p.get("model"),
            "o": p["outcome"], "e2e": p.get("e2e_ms"), "q": p.get("queue_ms"), "x": p.get("exec_ms"),
            "pt": p.get("prompt_tokens"), "ct": p.get("completion_tokens"), "c": p.get("charge_micros"),
            "at": occurred, "_tp": p.get("traceparent")}


_INSERT = text("""
INSERT INTO request_analytics (event_id, request_id, tenant_id, tier, model, outcome, e2e_ms, queue_ms,
    exec_ms, prompt_tokens, completion_tokens, charge_micros, occurred_at)
VALUES (:e, :r, :t, :tier, :m, :o, :e2e, :q, :x, :pt, :ct, :c, :at)
ON CONFLICT (event_id) DO NOTHING""")


async def _dead_letter(stream_id: str, fields: dict, reason: str, deliveries: int) -> None:
    async with dbm.SessionLocal() as s, s.begin():
        await s.execute(text("""INSERT INTO dead_letter_events (stream_id, raw, reason, deliveries)
            VALUES (:i, :raw, :why, :n) ON CONFLICT (stream_id) DO NOTHING"""),
            {"i": stream_id, "raw": json.dumps(fields)[:100_000], "why": reason[:200], "n": deliveries})
    M.PERSIST_EVENTS.labels("dead_letter").inc()
    log(logger, logging.ERROR, "dead-lettered event", stream_id=stream_id, reason=reason)


async def apply_entries(entries: list[tuple[str, dict]], consumer: str) -> dict:
    """Idempotently apply a batch, then XACK. Returns counts."""
    r = redis_client.get_redis()
    good, ack, counts = [], [], {"inserted": 0, "duplicate": 0, "dead_letter": 0}
    for sid, fields in entries:
        try:
            good.append((sid, _parse(fields)))
        except Malformed as e:
            await _dead_letter(sid, fields, str(e), 1)
            ack.append(sid)
            counts["dead_letter"] += 1
    if good:
        async with dbm.SessionLocal() as s, s.begin():
            from app.telemetry.tracing import continued
            for sid, row in good:
                tp = row.pop("_tp", None)
                with continued({"traceparent": tp} if tp else None, "persist.apply", request_id=row["r"],
                               outcome=row["o"]):
                    res = await s.execute(_INSERT, row)
                if res.rowcount == 1:
                    counts["inserted"] += 1
                else:
                    counts["duplicate"] += 1
        ack.extend(sid for sid, _ in good)
    if ack:
        await r.xack(settings.events_stream, settings.events_group, *ack)
    M.PERSIST_EVENTS.labels("inserted").inc(counts["inserted"])
    M.PERSIST_EVENTS.labels("duplicate").inc(counts["duplicate"])
    return counts


async def ensure_group() -> None:
    try:
        await redis_client.get_redis().xgroup_create(settings.events_stream, settings.events_group,
                                                     id="0", mkstream=True)
    except ResponseError as e:
        if "BUSYGROUP" not in str(e):
            raise


async def consume_once(consumer: str, block_ms: int = 1000) -> dict:
    r = redis_client.get_redis()
    resp = await r.xreadgroup(settings.events_group, consumer, {settings.events_stream: ">"},
                              count=settings.consumer_batch, block=block_ms)
    entries = [(sid, f) for _, msgs in (resp or []) for sid, f in msgs]
    return await apply_entries(entries, consumer) if entries else {}


async def recover_pending(consumer: str) -> dict:
    """Claim entries left pending by dead consumers; dead-letter poison messages."""
    r = redis_client.get_redis()
    res = await r.xautoclaim(settings.events_stream, settings.events_group, consumer,
                             min_idle_time=settings.consumer_claim_idle_ms, start_id="0-0",
                             count=settings.consumer_batch)
    claimed = [(sid, f) for sid, f in res[1] if f is not None]
    if not claimed:
        return {}
    info = await r.xpending_range(settings.events_stream, settings.events_group,
                                  min=claimed[0][0], max=claimed[-1][0], count=len(claimed) * 2)
    deliveries = {i["message_id"]: i["times_delivered"] for i in info}
    keep = []
    for sid, f in claimed:
        n = deliveries.get(sid, 1)
        if n > settings.consumer_max_deliveries:
            await _dead_letter(sid, f, "max_deliveries_exceeded", n)
            await r.xack(settings.events_stream, settings.events_group, sid)
        else:
            keep.append((sid, f))
    M.PERSIST_EVENTS.labels("retry").inc(len(keep))
    return await apply_entries(keep, consumer) if keep else {}


async def update_gauges() -> None:
    r = redis_client.get_redis()
    async with dbm.SessionLocal() as s:
        n = (await s.execute(text("SELECT count(*) FROM outbox_events WHERE published_at IS NULL"))).scalar_one()
    M.PERSIST_BACKLOG.set(n)
    try:
        p = await r.xpending(settings.events_stream, settings.events_group)
        M.STREAM_PENDING.set(p["pending"])
    except ResponseError:
        pass


async def _step(name: str, coro) -> bool:
    """Each loop step fails independently. The 30-min soak found that one failing step
    (stream reads) inside a single try-block silently stopped the reconciler too."""
    try:
        await coro
        return True
    except Exception as e:  # noqa: BLE001 — keep the loop alive; counted + logged per step
        M.DEP_ERRORS.labels("persistence", f"{name}:{type(e).__name__}"[:40]).inc()
        log(logger, logging.WARNING, "persistence step error", step=name, error=f"{type(e).__name__}: {e}")
        return False


async def _reconcile() -> None:
    async with dbm.SessionLocal() as s:
        await reconcile_expired(s)


async def run(stop: asyncio.Event, block_ms: int = 500, reconcile_every_s: float = 2.0) -> None:
    consumer = f"{socket.gethostname()}-{os.getpid()}"
    from app.telemetry.resources import ResourceSampler
    sampler = asyncio.create_task(ResourceSampler("persistence", engine=dbm.engine).run())
    # Blocking XREADGROUP needs a socket timeout LONGER than the block time. The shared client
    # uses a 0.5 s socket timeout, equal to the 500 ms block: 3,073 TimeoutErrors in the soak.
    redis_client.rebind_blocking(block_ms)
    await _step("ensure_group", ensure_group())
    log(logger, logging.INFO, "persistence worker started", consumer=consumer)
    loop = asyncio.get_running_loop()
    last_reconcile = last_recover = 0.0
    failures = 0
    while not stop.is_set():
        ok = await _step("publish", publish_outbox())
        ok &= await _step("consume", consume_once(consumer, block_ms=block_ms))
        now = loop.time()
        if now - last_reconcile >= reconcile_every_s:      # time-based, independent of other steps
            ok &= await _step("reconcile", _reconcile())
            last_reconcile = now
        if now - last_recover >= 5.0:
            ok &= await _step("recover_pending", recover_pending(consumer))
            await _step("gauges", update_gauges())
            last_recover = now
        failures = 0 if ok else failures + 1
        if failures:
            await asyncio.sleep(min(5.0, 0.1 * 2 ** min(failures, 6)))
    sampler.cancel()
    log(logger, logging.INFO, "persistence worker stopped")


def main() -> None:
    setup(settings.log_level)
    from app.telemetry.tracing import init_tracing
    init_tracing("slaforge-persistence")
    stop = asyncio.Event()

    async def _main():
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, stop.set)
        try:
            await run(stop)
        finally:
            await dbm.engine.dispose()

    asyncio.run(_main())
