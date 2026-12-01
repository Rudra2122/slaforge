"""Per-process singletons, built in the FastAPI lifespan (not at import time)."""
from __future__ import annotations

from dataclasses import dataclass, field

from app.admission.token_bucket import Admission
from app.config import settings
from app.resilience.circuit_breaker import CircuitBreaker
from app.routing.estimator import LatencyEstimator
from app.routing.router import FeasibilityRouter
from app.scheduler.scheduler import ModelScheduler
from app.workers.backends import build_backend

MODELS = ("small", "large")


@dataclass
class Runtime:
    backends: dict
    schedulers: dict
    breakers: dict
    estimator: LatencyEstimator
    router: FeasibilityRouter
    admission: Admission
    context_tokens: dict
    started: bool = False
    draining: bool = False
    inflight: int = 0
    background: list = field(default_factory=list)


_rt: Runtime | None = None


def build(redis) -> Runtime:
    global _rt
    backends = {m: build_backend(m) for m in MODELS}
    schedulers = {
        "small": ModelScheduler("small", settings.small_slots, settings.realtime_reserved_slots,
                                settings.queue_capacity_per_tier, fifo=settings.scheduler_policy == "fifo"),
        "large": ModelScheduler("large", settings.large_slots,
                                min(settings.realtime_reserved_slots, settings.large_slots - 1),
                                settings.queue_capacity_per_tier, fifo=settings.scheduler_policy == "fifo"),
    }
    breakers = {m: CircuitBreaker(m, settings.breaker_failure_threshold, settings.breaker_window_s,
                                  settings.breaker_open_s, settings.breaker_half_open_probes) for m in MODELS}
    est = LatencyEstimator(settings.router_window_s, settings.router_min_samples, settings.router_refresh_s,
                           {"small": settings.cold_start_small_ms, "large": settings.cold_start_large_ms})
    router = FeasibilityRouter(est, schedulers, breakers, settings.router_safety_margin, settings.routing_policy,
                               settings.router_preference)
    _rt = Runtime(backends=backends, schedulers=schedulers, breakers=breakers, estimator=est, router=router,
                  admission=Admission(redis, settings.global_max_inflight),
                  context_tokens={"small": settings.small_context_tokens, "large": settings.large_context_tokens})
    return _rt


def get() -> Runtime:
    if _rt is None:
        raise RuntimeError("runtime not initialised (lifespan not run)")
    return _rt
