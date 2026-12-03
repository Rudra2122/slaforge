"""Prometheus metrics, multiprocess-safe and cardinality-bounded.

V1: 4 Gunicorn workers each held their own registry; a scrape hit ONE worker and
saw ~1/4 of the counters. Labels included tenant_id and free-text routing reasons
(f"standard_small_p95_{x:.0f}ms..."), i.e. unbounded series. Histogram buckets began
at 50 ms while measured p95 was 28 ms, so the whole distribution sat in one bucket.

V2:
  * PROMETHEUS_MULTIPROC_DIR is set by gunicorn.conf.py; /metrics aggregates all
    workers via MultiProcessCollector; dead workers are marked in child_exit.
  * Labels are closed enums only: tier(3) x model(2|none) x outcome/reason(<=10).
    No tenant_id, no request_id (those live in Postgres / logs).
  * Units in seconds per Prometheus convention, with buckets resolving 1 ms..5 s and
    including the SLA boundaries (0.2 s, 0.4 s, 1 s, 2 s).
  * Gauges declare multiprocess_mode explicitly (never sum a shared global value).
"""
from __future__ import annotations

import os

from prometheus_client import (
    CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Gauge, Histogram, generate_latest,
)

LATENCY_BUCKETS_S = [0.001, 0.002, 0.005, 0.010, 0.015, 0.020, 0.025, 0.030, 0.050, 0.075,
                     0.100, 0.150, 0.200, 0.300, 0.400, 0.500, 0.750, 1.0, 2.0, 5.0]

REQUESTS_RECEIVED = Counter("slaforge_requests_received_total",
                            "Authenticated inference requests received (auth rejections are not counted)", ["tier"])
ADMISSION_REJECTED = Counter("slaforge_admission_rejected_total", "Rejected before admission",
                             ["tier", "reason"])
REQUESTS_TERMINAL = Counter("slaforge_requests_terminal_total", "Admitted requests by terminal outcome",
                            ["tier", "model", "outcome"])
DEADLINE_MISSES = Counter("slaforge_deadline_misses_total", "Completed after deadline or timed out",
                          ["tier", "kind"])
E2E_LATENCY = Histogram("slaforge_e2e_latency_seconds", "Server-side end-to-end latency (see SLA_CONTRACTS.md)",
                        ["tier", "outcome"], buckets=LATENCY_BUCKETS_S)
STAGE_LATENCY = Histogram("slaforge_stage_latency_seconds", "Per-stage latency",
                          ["stage"], buckets=LATENCY_BUCKETS_S)  # auth|admission|reserve|queue|exec|complete
ROUTING_DECISIONS = Counter("slaforge_routing_decisions_total", "Router decisions", ["tier", "model", "reason"])
ROUTE_PRED_ERROR = Histogram("slaforge_route_prediction_ratio", "actual_exec / predicted_exec",
                             ["model"], buckets=[0.25, 0.5, 0.75, 0.9, 1.0, 1.1, 1.25, 1.5, 2, 4])
TOKENS = Counter("slaforge_tokens_total", "Tokens processed", ["model", "kind"])  # kind=prompt|completion
CHARGED_MICROS = Counter("slaforge_charged_micros_total", "Settled charges (micro-USD)", ["tier", "model"])
QUEUE_DEPTH = Gauge("slaforge_queue_depth", "Queued requests (per process; summed = cluster total)",
                    ["model", "tier"], multiprocess_mode="livesum")
RUNNING = Gauge("slaforge_running", "Executing requests", ["model"], multiprocess_mode="livesum")
BREAKER_OPEN = Gauge("slaforge_breaker_open", "1 if breaker open in any process", ["model"],
                     multiprocess_mode="livemax")
DEP_ERRORS = Counter("slaforge_dependency_errors_total", "Dependency errors", ["dependency", "kind"])
EVENT_LOOP_LAG = Histogram("slaforge_event_loop_lag_seconds", "Event loop scheduling lag",
                           buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 1.0])
DRAINING = Gauge("slaforge_draining", "1 while shutting down", multiprocess_mode="livemax")
# persistence worker
PERSIST_BACKLOG = Gauge("slaforge_outbox_backlog", "Unpublished outbox rows", multiprocess_mode="livemax")
STREAM_PENDING = Gauge("slaforge_stream_pending", "Delivered-but-unacked stream entries",
                       multiprocess_mode="livemax")
PERSIST_EVENTS = Counter("slaforge_persist_events_total", "Consumer results", ["result"])
# result = inserted|duplicate|dead_letter|retry


def render() -> tuple[bytes, str]:
    d = os.environ.get("PROMETHEUS_MULTIPROC_DIR")
    if d:
        from prometheus_client import multiprocess
        reg = CollectorRegistry()
        multiprocess.MultiProcessCollector(reg)
        return generate_latest(reg), CONTENT_TYPE_LATEST
    from prometheus_client import REGISTRY
    return generate_latest(REGISTRY), CONTENT_TYPE_LATEST
