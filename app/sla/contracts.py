"""SLI / SLO / per-request deadline, kept as three separate things.

V1 conflated them: it compared each request's *model-reported* latency (a
hardcoded 5 ms / 15 ms from the mocks) with a "p95 budget" and called a miss an
SLA breach. That made "0 SLA breaches" true by construction.

V2:
  SLI      = end-to-end server-side latency of a request, measured with a monotonic
             clock from the moment the handler receives it until the completion
             transaction commits (boundary documented in docs/SLA_CONTRACTS.md).
  SLO      = an objective over a *population* of requests, e.g. p95(SLI) < 200 ms over
             a window. Evaluated offline from request_events (app/sla/slo.py), never
             per request.
  Deadline = a per-request bound used for admission and scheduling. A request
             whose deadline cannot be met is rejected early (predicted infeasible)
             or terminated (TIMED_OUT). A completed request that finished after
             its deadline is recorded as a deadline miss in sla_breaches.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Tier(str, Enum):
    REALTIME = "realtime"
    STANDARD = "standard"
    BATCH = "batch"


class Outcome(str, Enum):
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"            # internal / backend error after admission
    TIMED_OUT = "TIMED_OUT"      # execution exceeded the deadline and was cut off
    CANCELLED = "CANCELLED"      # client went away / shutdown cancellation
    EXPIRED = "EXPIRED"          # deadline passed while queued, or lease abandoned
    REJECTED = "REJECTED"        # admitted then rejected (e.g. no feasible model, queue full)


@dataclass(frozen=True)
class TierContract:
    tier: Tier
    deadline_ms: int            # per-request hard bound
    slo_percentile: float       # population objective
    slo_target_ms: int
    queue_policy: str           # documentation of behaviour when deadline is at risk


CONTRACTS: dict[Tier, TierContract] = {
    Tier.REALTIME: TierContract(Tier.REALTIME, deadline_ms=400, slo_percentile=0.95,
                                slo_target_ms=200, queue_policy="reject_if_infeasible"),
    Tier.STANDARD: TierContract(Tier.STANDARD, deadline_ms=2_000, slo_percentile=0.95,
                                slo_target_ms=1_000, queue_policy="bounded_queue_then_reject"),
    # batch: no latency SLO; an explicit job expiry instead of "999999 ms"
    Tier.BATCH: TierContract(Tier.BATCH, deadline_ms=600_000, slo_percentile=0.0,
                             slo_target_ms=0, queue_policy="expire_after_deadline"),
}


def contract_for(tier: str | Tier) -> TierContract:
    return CONTRACTS[Tier(tier)]
