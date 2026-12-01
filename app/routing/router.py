"""Deadline-feasibility router.

V1 escalated standard requests to the LARGE model when the SMALL model's p95 got
close to the SLA — without checking that the large model was faster (it is
slower) — and for realtime it returned "large" even when *neither* model looked
feasible ("realtime_tier_forced_large_no_good_option"). It also emitted reasons
like f"standard_small_p95_{x:.0f}ms" as Prometheus labels (unbounded cardinality).

V2: for each candidate model (in the tier's quality-preference order)
    T_hat = T_queue + T_exec_p95 * safety_margin
and pick the first model that is healthy (breaker allows) and has
T_hat <= remaining deadline. If none: reject with NO_FEASIBLE_MODEL instead of
running work that will miss. Batch has no latency objective and goes to the
cheapest model. Reasons are a closed enum.

Whether this beats a static policy is an empirical question: see
benchmarks/README.md (routing ablation: always_small / always_large / adaptive).
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from app.config import RoutingPolicy


class RoutingReason(str, Enum):
    WITHIN_DEADLINE = "within_deadline"           # preferred model feasible
    DEADLINE_FALLBACK = "deadline_fallback"       # preferred infeasible, fallback feasible
    BACKEND_UNHEALTHY = "backend_unhealthy"       # preferred breaker open, fallback used
    NO_FEASIBLE_MODEL = "no_feasible_model"
    COST_POLICY = "cost_policy"                   # batch -> cheapest
    STATIC_POLICY = "static_policy"               # ablation baselines


PREFERENCES = {
    "quality_first": {"realtime": ["large", "small"], "standard": ["large", "small"], "batch": ["small"]},
    "small_first": {"realtime": ["small", "large"], "standard": ["small", "large"], "batch": ["small"]},
}
PREFERENCE = PREFERENCES["quality_first"]  # backwards-compatible name used by unit tests


@dataclass
class RouteDecision:
    model: str | None
    reason: RoutingReason
    predicted_ms: float
    cold_start: bool = False


class FeasibilityRouter:
    def __init__(self, estimator, schedulers: dict, breakers: dict, margin: float,
                 policy: RoutingPolicy = RoutingPolicy.ADAPTIVE, preference: str = "quality_first",
                 hysteresis: float = 0.10):
        self.prefs = PREFERENCES[preference]
        # Hysteresis: once a (tier, workload segment) has fallen back from its preferred model,
        # the preferred model must fit within remaining*(1-h) -- not just remaining -- before
        # traffic returns to it. Without this, a segment whose estimate sits on the deadline
        # boundary flips models on every estimate refresh (tests/unit: test_hysteresis_*).
        self.hysteresis = hysteresis
        self._fell_back: dict[tuple, bool] = {}
        self.switches = 0
        self.est = estimator
        self.sched = schedulers
        self.breakers = breakers
        self.margin = margin
        self.policy = policy

    def predict(self, model: str, tier: str, n_in: int, n_out: int) -> tuple[float, bool]:
        p95, _, cold = self.est.p95(model, n_in, n_out)
        s = self.sched[model]
        queue_ms = 0.0
        if s.running >= s.slots or s.depth():
            queue_ms = (s.queued_work_ahead_ms(tier) + self.est.mean(model)) / s.slots
        return queue_ms + p95 * self.margin, cold

    def route(self, tier: str, remaining_ms: float, n_in: int, n_out: int) -> RouteDecision:
        if self.policy == RoutingPolicy.ALWAYS_SMALL:
            pred, cold = self.predict("small", tier, n_in, n_out)
            return RouteDecision("small", RoutingReason.STATIC_POLICY, pred, cold)
        if self.policy == RoutingPolicy.ALWAYS_LARGE:
            pred, cold = self.predict("large", tier, n_in, n_out)
            return RouteDecision("large", RoutingReason.STATIC_POLICY, pred, cold)

        from app.routing.estimator import bucket
        seg = (tier, *bucket(n_in, n_out))
        prefs = self.prefs[tier]
        skipped_unhealthy = False
        best_pred = float("inf")
        for i, m in enumerate(prefs):
            if not self.breakers[m].peek():
                skipped_unhealthy = True
                continue
            pred, cold = self.predict(m, tier, n_in, n_out)
            best_pred = min(best_pred, pred)
            if tier == "batch":
                return RouteDecision(m, RoutingReason.COST_POLICY, pred, cold)
            budget = remaining_ms
            if i == 0 and self._fell_back.get(seg) and len(prefs) > 1:
                budget = remaining_ms * (1.0 - self.hysteresis)
            if pred <= budget:
                was = self._fell_back.get(seg, False)
                self._fell_back[seg] = i != 0
                if was != (i != 0):
                    self.switches += 1
                if i == 0:
                    reason = RoutingReason.WITHIN_DEADLINE
                elif skipped_unhealthy:
                    reason = RoutingReason.BACKEND_UNHEALTHY
                else:
                    reason = RoutingReason.DEADLINE_FALLBACK
                return RouteDecision(m, reason, pred, cold)
        return RouteDecision(None, RoutingReason.NO_FEASIBLE_MODEL,
                             best_pred if best_pred != float("inf") else -1.0)
