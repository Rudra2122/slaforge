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

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError, OperationalError, SQLAlchemyError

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
from app.telemetry import tracing
from app.telemetry.logging import log
from app.workers.backends import BackendError, BackendQueueExpired, BackendQueueFull

router = APIRouter(tags=["inference"])
logger = logging.getLogger("slaforge.inference")
_IDEM_RE = re.compile(r"^[A-Za-z0-9_\-:.]{1,128}$")
# SQLAlchemyError covers pool-acquisition TimeoutError (a 500 in experiment A before this fix)
_DB_ERRORS = (OperationalError, DBAPIError, SQLAlchemyError, OSError, asyncio.TimeoutError, ConnectionError)


# Terminal writes run in DETACHED tasks. Starlette/anyio cancel scopes are level-triggered:
# once a request is cancelled, *every* later await in that scope raises again, so
# "catch CancelledError, then await the DB write" silently skips the write. A tracked
# background task outlives the cancelled scope; shutdown drains this set.
_BACKGROUND: set[asyncio.Task] = set()


def _spawn(coro) -> asyncio.Task:
    t = asyncio.ensure_future(coro)
    _BACKGROUND.add(t)
    t.add_done_callback(_BACKGROUND.discard)
    return t


async def drain_background(timeout: float) -> int:
    pending = list(_BACKGROUND)
    if pending:
        await asyncio.wait(pending, timeout=timeout)
    return len(pending)


async def _run_to_completion(coro_fn, on_committed_after_cancel=None):
    """Run a DB transaction in a detached task. If the caller is cancelled, the txn
    still finishes; if it committed, `on_committed_after_cancel(result)` is spawned
    as a tracked background task (we cannot await inside a cancelled anyio scope)."""
    task = _spawn(coro_fn())
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        if on_committed_after_cancel is not None:
            def _cb(t: asyncio.Task):
                if not t.cancelled() and t.exception() is None:
                    _spawn(on_committed_after_cancel(t.result()))
            task.add_done_callback(_cb)
        raise


class _Terminated(Exception):
    def __init__(self, exc):
        self.exc = exc


async def _write_failure(*, request_id, principal, tier, model, outcome, code, e2e, deadline_ms):
    try:
        async with dbm.SessionLocal() as s:
            await ledger.fail(s, request_id=request_id, tenant_id=principal.tenant_id, tier=tier,
                              model=model, outcome=outcome, error_code=code, e2e_ms=e2e,
                              deadline_ms=deadline_ms, lease_token=1)
    except _DB_ERRORS as e:
        M.DEP_ERRORS.labels("postgres", "fail_write").inc()
        log(logger, logging.ERROR, "terminal write failed; reconciler will expire",
            request_id=request_id, error=str(e))
    M.REQUESTS_TERMINAL.labels(tier, model or "none", outcome).inc()
    M.E2E_LATENCY.labels(tier, outcome).observe(e2e / 1000)
    if outcome in ("TIMED_OUT", "EXPIRED"):
        M.DEADLINE_MISSES.labels(tier, outcome.lower()).inc()


async def _finalize_failure(*, request_id, principal, tier, model, outcome, code, tl, deadline_ms):
    """Write a terminal non-success state; survives cancellation of the caller.
    If Postgres is unreachable the reservation lease expires and the reconciler
    finalises the request as EXPIRED instead (documented failure model)."""
    t = _spawn(_write_failure(request_id=request_id, principal=principal, tier=tier, model=model,
                              outcome=outcome, code=code, e2e=tl.e2e_ms_now(), deadline_ms=deadline_ms))
    await asyncio.shield(t)  # if *we* are cancelled here, the task still completes


@router.post("/inference/")
@router.post("/v2/inference")
async def run_inference(payload: InferenceRequest, principal: Principal = Depends(require_tenant),
                        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
    with tracing.span("inference", tier=principal.tier, tenant_id=principal.tenant_id) as root:
        try:
            return await _run_inference(payload, principal, idempotency_key, root)
        except HTTPException as e:
            if root is not None:
                code = e.detail.get("error") if isinstance(e.detail, dict) else str(e.detail)
                root.set_attribute("http.status_code", e.status_code)
                root.set_attribute("outcome.code", code or "")
                if e.status_code >= 500:
                    tracing.mark_error(root, code or "5xx")
            raise


async def _run_inference(payload, principal, idempotency_key, root):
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
        except _DB_ERRORS as e:
            M.DEP_ERRORS.labels("postgres", "idempotency_lookup").inc()
            log(logger, logging.ERROR, "idempotency lookup failed", error=f"{type(e).__name__}: {e}"[:500])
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
    if root is not None:
        root.set_attribute("request_id", request_id)
        root.set_attribute("model", model)
        root.set_attribute("routing.reason", dec.reason.value)
        root.set_attribute("routing.predicted_ms", round(dec.predicted_ms, 2))
    lease_ms = contract.deadline_ms + settings.reservation_grace_s * 1000
    t0 = now_ns()
    try:
        with tracing.span("admission"):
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

    async def _reserve():
        with tracing.span("reserve", amount_micros=reserve_amt):
            async with dbm.SessionLocal() as s:
                return await ledger.reserve(s, request_id=request_id, tenant_id=principal.tenant_id,
                                            amount_micros=reserve_amt, tier=tier, model=model,
                                            routing_reason=dec.reason.value, deadline_ms=contract.deadline_ms,
                                            idempotency_key=idempotency_key, payload_digest=digest,
                                            received_at=tl.wall_received,
                                            lease_seconds=(contract.deadline_ms / 1000) + settings.reservation_grace_s,
                                            trace_id=tracing.trace_id_hex())
    async def _cancelled_after_admit(_):
        await _write_failure(request_id=request_id, principal=principal, tier=tier, model=model,
                             outcome="CANCELLED", code="cancel_during_admission", e2e=tl.e2e_ms_now(),
                             deadline_ms=contract.deadline_ms)
    try:
        await _run_to_completion(_reserve, _cancelled_after_admit)
    except ledger.BudgetExhausted:
        M.ADMISSION_REJECTED.labels(tier, "budget").inc()
        raise err(402, "budget_exhausted")
    except ledger.NoBillingPeriod:
        M.ADMISSION_REJECTED.labels(tier, "no_billing_period").inc()
        raise err(403, "no_billing_period")
    except ledger.DuplicateIdempotencyKey:
        M.ADMISSION_REJECTED.labels(tier, "idempotency").inc()
        raise err(409, "request_in_progress")
    except _DB_ERRORS as e:
        M.DEP_ERRORS.labels("postgres", "reserve").inc()
        log(logger, logging.ERROR, "reserve failed", request_id=request_id, error=f"{type(e).__name__}: {e}"[:500])
        M.ADMISSION_REJECTED.labels(tier, "dependency").inc()
        raise err(503, "ledger_unavailable", headers={"Retry-After": "1"})
    M.STAGE_LATENCY.labels("reserve").observe((now_ns() - t0) / 1e9)
    tl.mark("admitted")

    # From here on the request is ADMITTED and must reach a terminal state.
    common = dict(request_id=request_id, principal=principal, tier=tier, model=model, tl=tl,
                  deadline_ms=contract.deadline_ms)
    sched = rt.schedulers[model]
    breaker = rt.breakers[model]
    p95, _, cold = rt.estimator.p95(model, n_in, payload.max_tokens)
    # Cold-start trap (found in experiment C): a conservative cold estimate >= deadline made the
    # scheduler reject every request as infeasible, so the segment never got a sample and never
    # warmed up. Cold estimates drive ROUTING only; the scheduler's infeasibility check uses
    # warmed estimates, and the hard deadline timeout still bounds execution.
    sched_est = 0.0 if cold else p95
    stop = threading.Event()
    allowed_by_breaker = False
    try:
        tl.mark("queued")
        M.QUEUE_DEPTH.labels(model, tier).inc()
        try:
            with tracing.span("queue", model=model):
                slot = await sched.acquire(tier, deadline, est_exec_ms=sched_est)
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
                with tracing.span("exec", model=model, max_tokens=payload.max_tokens):
                    result = await asyncio.wait_for(
                        backend_generate(rt, model, payload, stop,
                                         {"request_id": request_id, "tier": tier,
                                          "remaining_ms": deadline.remaining_ms, "est_exec_ms": sched_est,
                                          "traceparent": tracing.current_traceparent()}),
                        timeout=max(0.001, deadline.remaining_s))
                breaker.record_success()
            except asyncio.TimeoutError:
                stop.set()
                breaker.record_failure()
                await _finalize_failure(outcome="TIMED_OUT", code="execution_deadline", **common)
                raise _Terminated(err(504, "deadline_exceeded", request_id=request_id))
            except BackendQueueFull:
                breaker.release_probe()
                await _finalize_failure(outcome="REJECTED", code="model_server_queue_full", **common)
                raise _Terminated(err(503, "queue_full", headers={"Retry-After": "1"}, request_id=request_id))
            except BackendQueueExpired:
                breaker.release_probe()
                await _finalize_failure(outcome="EXPIRED", code="model_server_queue_expired", **common)
                raise _Terminated(err(504, "deadline_expired_in_queue", request_id=request_id))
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
        final_resp = {**response, "charge_micros": min(actual, reserve_amt),
                      "cost_usd": micros_to_usd_str(min(actual, reserve_amt)),
                      "deadline_met": e2e <= contract.deadline_ms}

        async def _complete(e2e=e2e, final_resp=final_resp):
            with tracing.span("complete"):
                return await _complete_inner(e2e, final_resp)

        async def _complete_inner(e2e, final_resp):
            async with dbm.SessionLocal() as s:
                return await ledger.complete(
                    s, request_id=request_id, tenant_id=principal.tenant_id, tier=tier, model=model,
                    lease_token=1, prompt_tokens=result.prompt_tokens,
                    completion_tokens=result.completion_tokens, actual_micros=actual,
                    pricing_version=settings.pricing_version, deadline_ms=contract.deadline_ms,
                    e2e_ms=e2e, queue_ms=tl.queue_ms(), exec_ms=exec_ms, queued_at=tl.wall_queued,
                    started_at=tl.wall_started, finished_at=tl.wall_finished, response=final_resp)
        try:
            res = await _run_to_completion(_complete)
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


async def backend_generate(rt, model, payload, stop, ctx=None):
    return await rt.backends[model].generate(payload.prompt, payload.max_tokens, stop, ctx)
