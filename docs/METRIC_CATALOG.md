# Metric catalog

Rules: units in seconds; labels are closed enums only (`tier`∈3, `model`∈{small,large,none}, `outcome`∈7, `reason`≤12, `stage`∈6). No `tenant_id`, no `request_id` — those live in Postgres (`request_events`, `request_analytics`) and logs. Aggregated across Gunicorn workers via `PROMETHEUS_MULTIPROC_DIR`; quantiles are computed from **summed buckets**, never by averaging per-worker quantiles.

| Metric | Type | Labels | Question it answers | Independent check |
|---|---|---|---|---|
| `slaforge_requests_received_total` | counter | tier | offered load reaching the handler | = client offered − connection errors (reconciliation.json) |
| `slaforge_admission_rejected_total` | counter | tier, reason | why load was shed before admission | client 4xx/503 breakdown |
| `slaforge_requests_terminal_total` | counter | tier, model, outcome | what happened to admitted work | = `request_events` by state |
| `slaforge_deadline_misses_total` | counter | tier, kind | SLA breaches | = `sla_breaches` rows |
| `slaforge_e2e_latency_seconds` | histogram | tier, outcome | SLI distribution | `request_events.e2e_ms` percentiles |
| `slaforge_stage_latency_seconds` | histogram | stage | where time goes (auth/admission/reserve/queue/exec/complete) | stage columns in `request_events` |
| `slaforge_routing_decisions_total` | counter | tier, model, reason | router behaviour | `request_events.routing_reason` |
| `slaforge_route_prediction_ratio` | histogram | model | is the router's latency model honest? | — |
| `slaforge_tokens_total` | counter | model, kind | token workload | `request_ledger` sums |
| `slaforge_charged_micros_total` | counter | tier, model | spend rate | `request_ledger.charge_micros` sum |
| `slaforge_queue_depth` | gauge (livesum) | model, tier | backlog | scheduler state |
| `slaforge_running` | gauge (livesum) | model | slot utilisation | — |
| `slaforge_breaker_open` | gauge (livemax) | model | dependency health | `/health/ready` |
| `slaforge_dependency_errors_total` | counter | dependency, kind | Redis/PG instability | logs |
| `slaforge_event_loop_lag_seconds` | histogram | — | blocking code on the loop | — |
| `slaforge_outbox_backlog` | gauge | — | persistence delay | `SELECT count(*) … published_at IS NULL` |
| `slaforge_stream_pending` | gauge | — | delivered-unacked events | `XPENDING` |
| `slaforge_persist_events_total` | counter | result | duplicates / retries / dead letters | `dead_letter_events` |

**Histogram buckets** (s): 0.001 0.002 0.005 0.010 0.015 0.020 0.025 0.030 0.050 0.075 0.100 0.150 0.200 0.300 0.400 0.500 0.750 1 2 5 — resolves the 1–30 ms region where V1's measured p95 sat (V1's first bucket was 50 ms) and includes every SLA boundary (0.2/0.4/1/2 s).

**Cardinality:** V1's `INFERENCE_LATENCY{tenant_id, model_used}` with 9 buckets is `tenants × 2 × 12` series and grows with every tenant; plus free-text routing reasons like `standard_small_p95_37ms_within_budget`. V2's largest family (`e2e_latency_seconds`) is `3 tiers × 7 outcomes × 23` ≤ 483 series regardless of tenant count.

**Not implemented:** hardware power/thermal as Prometheus metrics (collected per benchmark run into `power.json` instead), OpenTelemetry traces, histogram-vs-raw percentile error measurement.
