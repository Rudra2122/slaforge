# SLI / SLO / deadline contracts

| | Realtime | Standard | Batch |
|---|---|---|---|
| Per-request deadline | 400 ms | 2,000 ms | 600 s (job expiry) |
| SLO (population) | p95(SLI) ≤ 200 ms | p95(SLI) ≤ 1,000 ms | none |
| When the deadline looks infeasible | reject before admission (`503 no_feasible_model`) | bounded queue, then reject/expire | expire after 600 s |
| Model preference (quality order) | large → small | large → small | small (cost) |

**SLI** = server-side end-to-end latency (`request_events.e2e_ms`), monotonic clock:

```
t_received ─ admission (Redis Lua) ─ reserve (PG txn) ─ t_admitted
  ─ t_queued ─ [scheduler wait] ─ t_started ─ [backend] ─ t_finished
  ─ completion txn ─ t_persisted            e2e_ms = t_persisted − t_received
```
Not inside `e2e_ms`: TCP accept, HTTP parsing, auth dependency, response serialisation and network. The **client-side** latency in benchmark raw results covers those, measured from the *intended* send time (coordinated-omission corrected). Both are reported; the gap is not hidden.

Wall-clock UTC timestamps (`received_at`, `admitted_at`, `queued_at`, `execution_started_at`, `execution_completed_at`, `persisted_at`) are stored for historical analytics; durations always come from the monotonic clock.

**V1 difference:** V1 compared each request's *model-reported* latency (hardcoded 5 ms / 15 ms mock values) against a "p95 budget" and called a miss an SLA breach, so "0 SLA breaches" was true by construction. A p95 objective is a population statement; it says nothing about any single request.

**Breach records** (`sla_breaches`): `deadline_miss` (completed after its deadline), `timeout` (cut off at the deadline), `expired` (deadline passed while queued, or abandoned lease).

**Reproducing per-tier p95/p99 and availability:** `app/sla/slo.py::evaluate()` — failed, timed-out, cancelled and expired requests stay in the denominator.

These targets are design choices for a simulated workload, not commitments validated on real models.
