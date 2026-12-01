import pytest
from pydantic import ValidationError

from app.accounting.pricing import cost_micros, max_cost_micros
from app.config import RoutingPolicy
from app.resilience.circuit_breaker import CircuitBreaker, State
from app.routing.estimator import LatencyEstimator
from app.routing.router import FeasibilityRouter, RoutingReason
from app.scheduler.scheduler import ModelScheduler
from app.schemas.api import InferenceRequest, TenantCreate, usd_to_micros
from app.sla.lifecycle import IllegalTransition, check_transition
from app.workers.backends import SimTokenizer


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


# ── pricing ──────────────────────────────────────────────────────────────────
def test_pricing_is_integer_and_ceil():
    assert cost_micros("small", 1, 0) == 1          # 0.2 micros -> ceil 1
    assert cost_micros("small", 1000, 0) == 200
    assert cost_micros("large", 500, 500) == 800
    assert max_cost_micros("large", 10, 100) >= cost_micros("large", 10, 37)


def test_usd_to_micros_rejects_sub_micro():
    from decimal import Decimal
    assert usd_to_micros(Decimal("1.5")) == 1_500_000
    with pytest.raises(ValueError):
        usd_to_micros(Decimal("0.0000001"))


# ── validation ───────────────────────────────────────────────────────────────
@pytest.mark.parametrize("body", [
    {"prompt": "", "max_tokens": 5}, {"prompt": "   ", "max_tokens": 5}, {"prompt": "x", "max_tokens": 0},
    {"prompt": "x", "max_tokens": -3}, {"prompt": "x", "max_tokens": 10**6}, {"prompt": "a\x00b"},
    {"prompt": "x", "extra": 1}, {"prompt": "x" * 40_000},
])
def test_inference_request_rejects(body):
    with pytest.raises(ValidationError):
        InferenceRequest(**body)


@pytest.mark.parametrize("budget", ["NaN", "Infinity", "-1", "0", "1e12", "0.0000001"])
def test_tenant_budget_rejects_nonfinite(budget):
    with pytest.raises(ValidationError):
        TenantCreate(name="x", monthly_budget_usd=budget)


def test_unicode_prompt_accepted_and_counted():
    p = "naïve café 東京 🚀" * 100
    assert InferenceRequest(prompt=p, max_tokens=5)
    assert SimTokenizer().count(p) > len(p.split())  # not whitespace counting


# ── lifecycle ────────────────────────────────────────────────────────────────
def test_lifecycle_transitions():
    check_transition("ADMITTED", "QUEUED")
    check_transition("RUNNING", "COMPLETED")
    for src, dst in [("COMPLETED", "FAILED"), ("QUEUED", "COMPLETED"), ("EXPIRED", "RUNNING")]:
        with pytest.raises(IllegalTransition):
            check_transition(src, dst)


# ── circuit breaker ──────────────────────────────────────────────────────────
def test_breaker_opens_half_opens_closes():
    c = Clock()
    b = CircuitBreaker("m", failure_threshold=3, window_s=10, open_s=5, half_open_probes=1, clock=c)
    for _ in range(3):
        assert b.allow()
        b.record_failure()
    assert b.state == State.OPEN and not b.allow()
    c.t = 5.1
    assert b.allow() and b.state == State.HALF_OPEN
    assert not b.allow()  # only 1 probe
    b.record_success()
    assert b.state == State.CLOSED


def test_breaker_failures_outside_window_dont_count():
    c = Clock()
    b = CircuitBreaker("m", 3, window_s=1, open_s=5, half_open_probes=1, clock=c)
    b.record_failure(); c.t = 2; b.record_failure(); c.t = 4; b.record_failure()
    assert b.state == State.CLOSED


def test_breaker_half_open_failure_reopens():
    c = Clock()
    b = CircuitBreaker("m", 1, 10, 1, 1, clock=c)
    b.record_failure(); c.t = 1.5
    assert b.allow()
    b.record_failure()
    assert b.state == State.OPEN and not b.allow()


# ── estimator ────────────────────────────────────────────────────────────────
def test_estimator_cold_start_window_and_cache():
    c = Clock()
    e = LatencyEstimator(window_s=10, min_samples=5, refresh_s=1, cold_start={"small": 99, "large": 300}, clock=c)
    assert e.p95("small", 10, 10) == (99, 0, True)
    for v in range(1, 21):
        e.record("small", 10, 10, float(v))
    c.t = 1.1
    p, n, cold = e.p95("small", 10, 10)
    assert not cold and n == 20 and p == 19.0
    c.t = 20  # all observations outside window -> back to cold start
    assert e.p95("small", 10, 10)[2] is True
    # different workload segment is independent
    assert e.p95("small", 2000, 600)[0] == 99


# ── router ───────────────────────────────────────────────────────────────────
def _router(small_ms, large_ms, policy=RoutingPolicy.ADAPTIVE, breakers=None):
    c = Clock()
    e = LatencyEstimator(60, 1, 0, {"small": small_ms, "large": large_ms}, clock=c)
    sch = {"small": ModelScheduler("small", 4, 1, 10), "large": ModelScheduler("large", 2, 1, 10)}
    br = breakers or {m: CircuitBreaker(m, 1, 10, 100, 1, clock=c) for m in ("small", "large")}
    return FeasibilityRouter(e, sch, br, margin=1.0, policy=policy), br


def test_router_prefers_quality_when_feasible():
    r, _ = _router(80, 150)
    d = r.route("realtime", 170, 10, 10)
    assert d.model == "large" and d.reason == RoutingReason.WITHIN_DEADLINE


def test_router_falls_back_when_large_infeasible():
    r, _ = _router(80, 190)
    d = r.route("realtime", 170, 10, 10)
    assert d.model == "small" and d.reason == RoutingReason.DEADLINE_FALLBACK


def test_router_rejects_when_nothing_feasible():
    """V1 returned 'large' here ('forced_large_no_good_option')."""
    r, _ = _router(300, 500)
    assert r.route("realtime", 200, 10, 10).model is None


def test_router_skips_open_breaker():
    r, br = _router(80, 100)
    br["large"].record_failure()
    d = r.route("standard", 1000, 10, 10)
    assert d.model == "small" and d.reason == RoutingReason.BACKEND_UNHEALTHY


def test_router_batch_cost_policy_and_static_policies():
    r, _ = _router(80, 100)
    assert r.route("batch", 10**6, 10, 10).reason == RoutingReason.COST_POLICY
    assert _router(80, 100, RoutingPolicy.ALWAYS_LARGE)[0].route("realtime", 1, 1, 1).model == "large"


def test_routing_reason_cardinality_is_bounded():
    assert len(list(RoutingReason)) <= 8


# ── hysteresis ───────────────────────────────────────────────────────────────
def test_hysteresis_prevents_flapping_at_the_boundary():
    """Preferred model's estimate oscillates +-2% around the deadline. Without hysteresis the
    decision flips every time; with 10% hysteresis it falls back once and stays."""
    from app.routing.router import PREFERENCES

    def run(h):
        c = Clock()
        est = LatencyEstimator(60, 1, 0, {"small": 100.0, "large": 30.0}, clock=c)
        sch = {"small": ModelScheduler("small", 4, 1, 10), "large": ModelScheduler("large", 4, 1, 10)}
        br = {m: CircuitBreaker(m, 100, 10, 1, 1, clock=c) for m in ("small", "large")}
        r = FeasibilityRouter(est, sch, br, margin=1.0, preference="small_first", hysteresis=h)
        picks = []
        for i in range(40):
            est.cold["small"] = 100.0 * (1.02 if i % 2 else 0.98)   # straddles a 100 ms budget
            picks.append(r.route("realtime", 100.0, 10, 10).model)
        return r.switches, picks
    flappy, _ = run(0.0)
    stable, picks = run(0.10)
    assert flappy >= 30
    assert stable == 1 and set(picks[2:]) == {"large"}


# ── CompilerBench profile import ─────────────────────────────────────────────
import os as _os
FX = _os.path.join(_os.path.dirname(_os.path.dirname(__file__)), "fixtures", "compilerbench_run")
M3 = {"machine": "arm64", "system": "Darwin", "chip": "Apple M3"}


def test_compilerbench_profile_predicts_exec():
    from app.routing.profiles import load_compilerbench_run
    p = load_compilerbench_run(FX, "small_fx", "mlx", host=M3)
    assert p.compatible and p.perplexity == 14.2 and p.mj_per_token == 35.0
    assert p.predict_exec_ms(128, 50) == pytest.approx(20 + 50 / 100 * 1000)
    mid = p.predict_exec_ms(576, 10)              # halfway between 128 and 1024
    assert mid == pytest.approx(55 + 10 / 90 * 1000)


def test_compilerbench_profile_rejects_other_hardware_or_runtime():
    from app.routing.profiles import ProfileIncompatible, load_compilerbench_run
    with pytest.raises(ProfileIncompatible, match="chip"):
        load_compilerbench_run(FX, "small_fx", "mlx", host={"machine": "x86_64", "system": "Linux"} | {"chip": "Xeon"})
    with pytest.raises(ProfileIncompatible, match="backend"):
        load_compilerbench_run(FX, "small_fx", "transformers", host=M3)
    with pytest.raises(ProfileIncompatible, match="errors"):
        load_compilerbench_run(FX, "broken_fx", "mlx", host=M3)
    p = load_compilerbench_run(FX, "small_fx", "transformers", host=M3, allow_mismatch=True)
    assert not p.compatible


def test_compilerbench_priors_replace_cold_start_until_live_samples():
    from app.routing.profiles import ProfilePriors, load_compilerbench_run
    pri = ProfilePriors({"small": load_compilerbench_run(FX, "small_fx", "mlx", host=M3)})
    c = Clock()
    e = LatencyEstimator(60, 3, 0, {"small": 999.0, "large": 999.0}, clock=c, prior=pri)
    assert e.p95("small", 128, 50)[0] == pytest.approx(520.0)     # prior, not 999
    assert e.p95("large", 128, 50)[0] == 999.0                    # no profile -> flat default
    for _ in range(3):
        e.record("small", 128, 50, 42.0)
    assert e.p95("small", 128, 50)[0] == 42.0                     # live data wins
