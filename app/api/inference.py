"""Inference endpoint: the full admitted-request lifecycle.

Invariant: once budget is reserved (request ADMITTED), the request reaches exactly
one terminal state, written by this handler or — if this process dies — by the
reconciler when the reservation lease expires.
"""
from __future__ import annotations

import asyncio
import logging
import random
import re
import threading
import uuid

from fastapi import APIRouter, Depends, Header
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError, OperationalError

from app import db as dbm
from app import runtime as rtm
from app.accounting import ledger
from app.accounting.pricing import cost_micros, max_cost_micros
from app.admission.token_bucket import AdmissionUnavailable, Quota
from app.api.deps import err, require_tenant
from app.auth.service import Principal
from app.config import settings
from app.routing.router import RoutingReason
from app.scheduler.scheduler import Expired, QueueFull, SchedulerClosed
from app.schemas.api import InferenceRequest, micros_to_usd_str
from app.sla.contracts import contract_for
from app.sla.deadline import Deadline, now_ns
from app.sla.lifecycle import Timeline
from app.telemetry import metrics as M
from app.telemetry.logging import log
from app.workers.backends import BackendError

router = APIRouter(tags=["inference"])
logger = logging.getLogger("slaforge.inference")
_IDEM_RE = re.compile(r"^[A-Za-z0-9_\-:.]{1,128}$")
_DB_ERRORS = (OperationalError, DBAPIError, OSError, asyncio.TimeoutError, ConnectionError)


class _Terminated(Exception):
    def __init__(self, exc):
        self.exc = exc


async def _finalize_failure(*, request_id, principal, tier, model, outcome, code, tl, deadline_ms):
    """Write a terminal non-success state. Shielded so cancellation cannot skip it.
    If Postgres is unreachable the reservation lease expires and the reconciler
    finalises the request as EXPIRED instead (documented failure model)."""
    e2e = tl.e2e_ms_now()

    async def _do():
        try:
            async with dbm.SessionLocal() as s:
                await ledger.fail(s, request_id=request_id, tenant_id=principal.tenant_id, tier=tier,
                                  model=model, outcome=outcome, error_code=code, e2e_ms=e2e,
                                  deadline_ms=deadline_ms, lease_token=1)
        except _DB_ERRORS as e:
            M.DEP_ERRORS.labels("postgres", "fail_write").inc()
            log(logger, logging.ERROR, "terminal write failed; reconciler will expire",
                request_id=request_id, error=str(e))

    await asyncio.shield(_do())
    M.REQUESTS_TERMINAL.labels(tier, model or "none", outcome).inc()
    M.E2E_LATENCY.labels(tier, outcome).observe(e2e / 1000)
    if outcome in ("TIMED_OUT", "EXPIRED"):
        M.DEADLINE_MISSES.labels(tier, outcome.lower()).inc()


@router.post("/inference/")
@router.post("/v2/inference")
async def run_inference(payload: InferenceRequest, principal: Principal = Depends(require_tenant),
                        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
    rt = rtm.get()
    tl = Timeline()
    tier = principal.tier
    contract = contract_for(tier)
    deadline = Deadline(contract.deadline_ms, start_ns=tl.t_received)
    M.REQUESTS_RECEIVED.labels(tier).inc()

    def reject(status, code, reason=None, **kw):
        M.ADMISSION_REJECTED.labels(tier, reason or code).inc()
        return err(status, code, **kw)

    if rt.draining:
        raise reject(503, "shutting_down", headers={"Retry-After": "2"})
    if payload.max_tokens > principal.max_tokens_per_request:
        raise reject(422, "max_tokens_exceeds_tenant_limit", "validation",
                     detail=f"limit={principal.max_tokens_per_request}")
    if idempotency_key is not None and not _IDEM_RE.match(idempotency_key):
        raise reject(422, "invalid_idempotency_key", "validation")

    digest = ledger.payload_hash({"prompt": payload.prompt, "max_tokens": payload.max_tokens})

    # ── idempotent replay ───────────────────────────────────────────────────
    if idempotency_key:
        try:
            async with dbm.SessionLocal() as s:
                prev = await ledger.lookup_idempotent(s, principal.tenant_id, idempotency_key)
        except _DB_ERRORS:
            raise reject(503, "ledger_unavailable", "dependency", headers={"Retry-After": "1"})
        if prev:
            if prev["payload_hash"] != digest:
                raise reject(422, "idempotency_key_reused_with_different_payload", "idempotency")
            if prev["state"] == "COMPLETED" and prev["response_json"]:
                return JSONResponse(prev["response_json"], headers={"Idempotent-Replay": "true"})
            if prev["state"] in ("ADMITTED", "QUEUED", "RUNNING"):
                raise reject(409, "request_in_progress", "idempotency", request_id=prev["request_id"])
            raise reject(409, "previous_attempt_failed_use_new_key", "idempotency",
                         request_id=prev["request_id"], previous_state=prev["state"])

    # ── routing (deadline feasibility) ──────────────────────────────────────
    n_in_route = rt.backends["small"].tokenizer.count(payload.prompt)
    dec = rt.router.route(tier, deadline.remaining_ms, n_in_route, payload.max_tokens)
    M.ROUTING_DECISIONS.labels(tier, dec.model or "none", dec.reason.value).inc()
    if dec.model is None:
        raise reject(503, "no_feasible_model", RoutingReason.NO_FEASIBLE_MODEL.value,
                     headers={"Retry-After": "1"}, predicted_ms=round(dec.predicted_ms, 1),
                     deadline_ms=contract.deadline_ms)
    model = dec.model
    backend = rt.backends[model]
    n_in = backend.tokenizer.count(payload.prompt)
    if n_in + payload.max_tokens > rt.context_tokens[model]:
        # reject, never silently truncate (and never bill for text we did not process)
        raise reject(422, "context_length_exceeded", "validation",
                     detail=f"input={n_in} + max_tokens={payload.max_tokens} > {rt.context_tokens[model]}")

    # ── admission: rate + token workload + concurrency, atomically ──────────
    request_id = str(uuid.uuid4())
    lease_ms = contract.deadline_ms + settings.reservation_grace_s * 1000
    t0 = now_ns()
    try:
        d = await rt.admission.try_admit(
            principal.tenant_id,
            Quota(principal.requests_per_minute, principal.burst, principal.tokens_per_minute,
                  principal.max_concurrent),
            n_in + payload.max_tokens, request_id, lease_ms)
    except AdmissionUnavailable:
        M.DEP_ERRORS.labels("redis", "admission").inc()
        raise reject(503, "admission_unavailable", "dependency", headers={"Retry-After": "1"})
    M.STAGE_LATENCY.labels("admission").observe((now_ns() - t0) / 1e9)
    if not d.allowed:
        if d.reason == "tokens_exceed_capacity":
            raise reject(422, "request_exceeds_token_quota", d.reason)
        hdr = {"Retry-After": str(int(d.retry_after_s or 1))}
        raise reject(429, f"limit_{d.reason}", d.reason, headers=hdr)

    rt.inflight += 1
    try:
        return await _admitted_path(rt, tl, deadline, contract, principal, payload, idempotency_key,
                                    digest, request_id, model, dec, n_in)
    finally:
        rt.inflight -= 1
        await rt.admission.release(principal.tenant_id, request_id)


async def _admitted_path(rt, tl, deadline, contract, principal, payload, idempotency_key, digest,
                         request_id, model, dec, n_in):
    tier = principal.tier
    reserve_amt = max_cost_micros(model, n_in, payload.max_tokens)
    t0 = now_ns()
    try:
        async with dbm.SessionLocal() as s:
            await ledger.reserve(s, request_id=request_id, tenant_id=principal.tenant_id,
                                 amount_micros=reserve_amt, tier=tier, model=model,
                                 routing_reason=dec.reason.value, deadline_ms=contract.deadline_ms,
                                 idempotency_key=idempotency_key, payload_digest=digest,
                                 received_at=tl.wall_received,
                                 lease_seconds=(contract.deadline_ms / 1000) + settings.reservation_grace_s)
    except ledger.BudgetExhausted:
        M.ADMISSION_REJECTED.labels(tier, "budget").inc()
        raise err(402, "budget_exhausted")
    except ledger.NoBillingPeriod:
        M.ADMISSION_REJECTED.labels(tier, "no_billing_period").inc()
        raise err(403, "no_billing_period")
    except ledger.DuplicateIdempotencyKey:
        M.ADMISSION_REJECTED.labels(tier, "idempotency").inc()
        raise err(409, "request_in_progress")
    except _DB_ERRORS:
        M.DEP_ERRORS.labels("postgres", "reserve").inc()
        M.ADMISSION_REJECTED.labels(tier, "dependency").inc()
        raise err(503, "ledger_unavailable", headers={"Retry-After": "1"})
    M.STAGE_LATENCY.labels("reserve").observe((now_ns() - t0) / 1e9)
    tl.mark("admitted")

    # From here on the request is ADMITTED and must reach a terminal state.
    common = dict(request_id=request_id, principal=principal, tier=tier, model=model, tl=tl,
                  deadline_ms=contract.deadline_ms)
    sched = rt.schedulers[model]
    breaker = rt.breakers[model]
    p95, _, _ = rt.estimator.p95(model, n_in, payload.max_tokens)
    stop = threading.Event()
    allowed_by_breaker = False
    try:
        tl.mark("queued")
        M.QUEUE_DEPTH.labels(model, tier).inc()
        try:
            slot = await sched.acquire(tier, deadline, est_exec_ms=p95)
        except QueueFull:
            await _finalize_failure(outcome="REJECTED", code="queue_full", **common)
            raise _Terminated(err(503, "queue_full", headers={"Retry-After": "1"}, request_id=request_id))
        except Expired as e:
            await _finalize_failure(outcome="EXPIRED", code=str(e), **common)
            raise _Terminated(err(504, "deadline_expired_in_queue", request_id=request_id))
        except SchedulerClosed:
            await _finalize_failure(outcome="CANCELLED", code="shutdown", **common)
            raise _Terminated(err(503, "shutting_down", request_id=request_id))
        finally:
            M.QUEUE_DEPTH.labels(model, tier).dec()

        async with slot:
            tl.mark("started")
            M.STAGE_LATENCY.labels("queue").observe((tl.queue_ms() or 0) / 1000)
            if not breaker.allow():
                await _finalize_failure(outcome="REJECTED", code="backend_unhealthy", **common)
                raise _Terminated(err(503, "backend_unhealthy", headers={"Retry-After": "2"},
                                      request_id=request_id))
            allowed_by_breaker = True
            M.RUNNING.labels(model).inc()
            try:
                result = await asyncio.wait_for(backend_generate(rt, model, payload, stop),
                                                timeout=max(0.001, deadline.remaining_s))
                breaker.record_success()
            except asyncio.TimeoutError:
                stop.set()
                breaker.record_failure()
                await _finalize_failure(outcome="TIMED_OUT", code="execution_deadline", **common)
                raise _Terminated(err(504, "deadline_exceeded", request_id=request_id))
            except BackendError as e:
                breaker.record_failure()
                await _finalize_failure(outcome="FAILED", code="backend_error", **common)
                log(logger, logging.WARNING, "backend error", request_id=request_id, model=model, error=str(e))
                raise _Terminated(err(502, "backend_error", request_id=request_id))
            finally:
                M.RUNNING.labels(model).dec()
            tl.mark("finished")
    except _Terminated as t:
        raise t.exc
    except asyncio.CancelledError:
        stop.set()
        if allowed_by_breaker:
            breaker.release_probe()
        await _finalize_failure(outcome="CANCELLED", code="client_or_shutdown_cancel", **common)
        raise

    exec_ms = tl.exec_ms() or 0.0
    M.STAGE_LATENCY.labels("exec").observe(exec_ms / 1000)
    rt.estimator.record(model, n_in, payload.max_tokens, exec_ms)
    rt.estimator.record_prediction(p95, exec_ms)
    if p95 > 0:
        M.ROUTE_PRED_ERROR.labels(model).observe(exec_ms / p95)

    actual = cost_micros(model, result.prompt_tokens, result.completion_tokens)
    response = {
        "request_id": request_id, "text": result.text, "model_used": model,
        "routing_reason": dec.reason.value, "tier": tier, "backend_mode": settings.backend_mode.value,
        "prompt_tokens": result.prompt_tokens, "completion_tokens": result.completion_tokens,
        "finish_reason": result.finish_reason, "deadline_ms": contract.deadline_ms,
    }
    # ── durable completion (bounded retry; the txn is fenced so retries are safe) ──
    t0 = now_ns()
    res = None
    for attempt in range(3):
        e2e = tl.e2e_ms_now()
        response["latency"] = {"e2e_ms": round(e2e, 3), "queue_ms": tl.queue_ms(), "exec_ms": round(exec_ms, 3)}
        try:
            async with dbm.SessionLocal() as s:
                res = await asyncio.shield(ledger.complete(
                    s, request_id=request_id, tenant_id=principal.tenant_id, tier=tier, model=model,
                    lease_token=1, prompt_tokens=result.prompt_tokens,
                    completion_tokens=result.completion_tokens, actual_micros=actual,
                    pricing_version=settings.pricing_version, deadline_ms=contract.deadline_ms,
                    e2e_ms=e2e, queue_ms=tl.queue_ms(), exec_ms=exec_ms, queued_at=tl.wall_queued,
                    started_at=tl.wall_started, finished_at=tl.wall_finished,
                    response={**response, "charge_micros": min(actual, reserve_amt),
                              "cost_usd": micros_to_usd_str(min(actual, reserve_amt)),
                              "deadline_met": e2e <= contract.deadline_ms}))
            break
        except ledger.StaleCompletion:
            M.REQUESTS_TERMINAL.labels(tier, model, "STALE").inc()
            raise err(504, "request_expired_before_completion", request_id=request_id)
        except _DB_ERRORS as e:
            M.DEP_ERRORS.labels("postgres", "complete").inc()
            if attempt == 2:
                log(logger, logging.ERROR, "completion not persisted; not billed; reconciler will expire",
                    request_id=request_id, error=str(e))
                raise err(503, "completion_not_persisted", request_id=request_id,
                          detail="result discarded and not billed; retry with the same Idempotency-Key "
                                 "after the request expires, or with a new key")
            await asyncio.sleep(0.02 * (2 ** attempt) * (0.5 + random.random()))
    M.STAGE_LATENCY.labels("complete").observe((now_ns() - t0) / 1e9)

    e2e = response["latency"]["e2e_ms"]
    M.REQUESTS_TERMINAL.labels(tier, model, "COMPLETED").inc()
    M.E2E_LATENCY.labels(tier, "COMPLETED").observe(e2e / 1000)
    M.TOKENS.labels(model, "prompt").inc(result.prompt_tokens)
    M.TOKENS.labels(model, "completion").inc(result.completion_tokens)
    M.CHARGED_MICROS.labels(tier, model).inc(res["charge_micros"])
    if res["deadline_missed"]:
        M.DEADLINE_MISSES.labels(tier, "completed_late").inc()
    response.update(charge_micros=res["charge_micros"], cost_usd=micros_to_usd_str(res["charge_micros"]),
                    deadline_met=not res["deadline_missed"])
    return response


async def backend_generate(rt, model, payload, stop):
    return await rt.backends[model].generate(payload.prompt, payload.max_tokens, stop)
