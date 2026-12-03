"""Dedicated model-serving process (plan item 16).

V1/V2-early: each Gunicorn API worker built its own backend, so with REAL models four
workers meant four copies of the weights and four uncoordinated schedulers competing
for one GPU/ANE.

Now:  API workers (stateless gateway)  --HTTP-->  one model server per model
  * the model is loaded ONCE (GET /stats -> loads == 1 regardless of API worker count)
  * the server owns the per-model ModelScheduler, so tier priority, reserved realtime
    slots, DRR and deadline expiry are enforced at the real bottleneck, across all API
    workers
  * cancellation: the API calls POST /cancel/{request_id}; the server sets the request's
    stop event, which the REAL backend checks between decode steps

Run:  python -m app.model_server --model small --port 8201
API:  MODEL_SERVER_SMALL_URL=http://127.0.0.1:8201  MODEL_SERVER_LARGE_URL=...
"""
from __future__ import annotations

import argparse
import asyncio
import os
import threading
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.config import settings
from app.scheduler.scheduler import Expired, ModelScheduler, QueueFull, SchedulerClosed
from app.sla.deadline import Deadline
from app.workers.backends import FAULTS, BackendError, build_backend


class GenerateReq(BaseModel):
    request_id: str = Field(min_length=1, max_length=64)
    prompt: str
    max_tokens: int = Field(ge=1)
    tier: str = Field(pattern="^(realtime|standard|batch)$")
    deadline_ms: float = Field(gt=0)
    est_exec_ms: float = 0.0


def create_app(model: str) -> FastAPI:
    from contextlib import asynccontextmanager
    state = {"backend": None, "loads": 0, "stops": {}, "completed": 0, "cancelled": 0, "expired": 0,
             "rejected": 0, "failed": 0, "started_at": time.time()}
    slots = settings.small_slots if model == "small" else settings.large_slots
    sched = ModelScheduler(model, slots, min(settings.realtime_reserved_slots, slots - 1),
                           settings.queue_capacity_per_tier, fifo=settings.scheduler_policy == "fifo")

    @asynccontextmanager
    async def lifespan(_app):
        from app.telemetry.tracing import init_tracing
        init_tracing(f"slaforge-model-{model}")
        state["backend"] = build_backend(model)
        state["loads"] += 1
        from app.telemetry.resources import ResourceSampler
        state["sampler"] = asyncio.create_task(ResourceSampler(f"model_{model}").run())
        try:
            yield
        finally:
            sched.close()
            for ev in state["stops"].values():
                ev.set()
            state["sampler"].cancel()

    app = FastAPI(title=f"slaforge-model-{model}", lifespan=lifespan)

    @app.post("/generate")
    async def generate(req: GenerateReq, request: Request):
        from app.telemetry.tracing import continued, mark_error
        with continued(dict(request.headers), "model.generate", model=model, tier=req.tier,
                       request_id=req.request_id) as sp:
            resp = await _generate(req)
            if isinstance(resp, JSONResponse) and resp.status_code >= 500:
                mark_error(sp, f"http_{resp.status_code}")
            return resp

    async def _generate(req: GenerateReq):
        dl = Deadline(int(req.deadline_ms))
        stop = threading.Event()
        state["stops"][req.request_id] = stop
        try:
            try:
                slot = await sched.acquire(req.tier, dl, req.est_exec_ms)
            except QueueFull:
                state["rejected"] += 1
                return JSONResponse({"error": "queue_full"}, status_code=503)
            except Expired as e:
                state["expired"] += 1
                return JSONResponse({"error": "deadline_expired_in_queue", "detail": str(e)}, status_code=504)
            except SchedulerClosed:
                return JSONResponse({"error": "shutting_down"}, status_code=503)
            async with slot:
                queue_ms = dl.elapsed_ms
                t0 = time.perf_counter()
                try:
                    r = await asyncio.wait_for(state["backend"].generate(req.prompt, req.max_tokens, stop,
                                                                             {"tier": req.tier}),
                                               timeout=max(0.001, dl.remaining_s))
                except asyncio.TimeoutError:
                    stop.set()
                    state["failed"] += 1
                    return JSONResponse({"error": "deadline_exceeded"}, status_code=504)
                except BackendError as e:
                    state["failed"] += 1
                    return JSONResponse({"error": "backend_error", "detail": str(e)}, status_code=502)
                exec_ms = (time.perf_counter() - t0) * 1000
            if stop.is_set():
                state["cancelled"] += 1
            else:
                state["completed"] += 1
            return {"text": r.text, "prompt_tokens": r.prompt_tokens, "completion_tokens": r.completion_tokens,
                    "ttft_ms": r.ttft_ms, "finish_reason": r.finish_reason, "server_queue_ms": queue_ms,
                    "server_exec_ms": exec_ms, "gpu_wait_ms": getattr(r, "gpu_wait_ms", 0.0),
                    "yields": getattr(r, "yields", 0)}
        except asyncio.CancelledError:
            stop.set()
            state["cancelled"] += 1
            raise
        finally:
            state["stops"].pop(req.request_id, None)

    @app.post("/cancel/{request_id}")
    async def cancel(request_id: str):
        ev = state["stops"].get(request_id)
        if ev:
            ev.set()
        return {"cancelled": bool(ev)}

    @app.post("/count_tokens")
    async def count(body: dict):
        return {"tokens": state["backend"].tokenizer.count(body.get("text", ""))}

    @app.get("/metrics")
    async def metrics():
        from fastapi.responses import Response
        from app.telemetry.metrics import render
        body, ctype = render()
        return Response(body, media_type=ctype)

    @app.get("/health")
    async def health():
        return {"model": model, "loaded": state["backend"] is not None, "mode": settings.backend_mode.value}

    @app.get("/stats")
    async def stats():
        return {k: v for k, v in state.items() if k not in ("backend", "stops", "sampler")} | {
            "inflight": len(state["stops"]), "running": sched.running, "queued": sched.depth(),
            "slots": sched.slots, "reserved_realtime": sched.reserved,
            "gate": state["backend"].gate.stats() if hasattr(state["backend"], "gate") else None}

    if os.environ.get("MODEL_SERVER_TEST_HOOKS") == "1":
        @app.post("/_faults")
        async def faults(body: dict):
            f = FAULTS[model]
            for k, v in body.items():
                setattr(f, k, v)
            return {"ok": True}

    return app


def main() -> None:
    import uvicorn
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["small", "large"], required=True)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, required=True)
    a = ap.parse_args()
    uvicorn.run(create_app(a.model), host=a.host, port=a.port, log_level="warning", workers=1)


if __name__ == "__main__":
    main()
