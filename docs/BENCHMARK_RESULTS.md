# Benchmark results

All tables below are generated from `results/*/` by `benchmarks/build_results_doc.py`. Each row links to an immutable run directory with a manifest (commit, hardware fingerprint, config, checksums). **Sandbox hardware: 2 vCPU Linux VM shared by the load generator, API, Postgres, Redis and persistence worker. Re-run on the M3 before quoting any number.**

How to read: latency is client-side, measured from the *intended* send time. "valid ❌" means the load generator fell behind its schedule (dispatch-lag p99 ≥ 50 ms). Those rows' latencies are lower bounds; use them only for outcome/error counts. "recon ✅" means client successes = Postgres COMPLETED = Prometheus (all workers) = ledger rows = analytics rows, and no request was left non-terminal.

## What the experiments show

**A — capacity (no inference work).** Highest load with 100% success and a valid run: V1 ≈ 300 rps, V0 (reconstructed) ≈ 200 rps, V2 ≈ 200 rps. V2 is slower than V1 at every load point: it does two durable Postgres transactions per request, and V1 does none on the hot path. Above capacity V0 and V1 return HTTP 500s; V2 sheds load with 429/503/504 and still reconciles exactly.

**A, before/after (V2 only).** Three generations at 100 rps: p99 86.8 → 54.8 → 35.2 ms, and 200 rps went from collapsing to sustained. Each change came from evidence. Stage-latency metrics showed reserve + complete ≈ 90% of server time, so I collapsed each into one round trip. Per-process CPU attribution then showed V2's API workers using ~4.6× V1's CPU, and py-spy put pool pre-ping and `BaseHTTPMiddleware` on the hot path. I removed both.

**R — repeatability at 100 rps (5 seeds each).** V1 p99 16.6 ± 1.6 ms (CV 0.09); V2 p99 28.8 ± 9.1 ms (CV 0.32). V2's tail is noisy on this shared box, so the regression gate's 15% p99 threshold would false-alarm here. The gate thresholds must be calibrated on controlled hardware (as the gate's docstring says), and shared CI runs `--mode smoke` only.

**B — noisy neighbour (simulated backend, small-model slots are the bottleneck).** Realtime 15 rps constant, batch 140 rps flood. With no protection (one FIFO queue), realtime gets 0.4 rps of deadline-meeting goodput out of 15. Adding the batch rate limit gives 14.0 rps (p99 385 ms, 35 errors). Adding the batch concurrency limit gives 15.0 rps (p99 109 ms, 0 errors). The tiered scheduler (reserved realtime slot + priority + DRR) gives 15.0 rps (p99 67 ms, 0 errors). The cost is batch throughput (135.7 → 37.8 rps): a reserved slot is idle capacity whenever realtime doesn't need it, and with only 2 slots per process that granularity is coarse.

**C — routing ablation (simulated; large model is the bottleneck).** `always_small` and `adaptive/small_first` are equivalent here: standard goodput 59.8 rps, p99 ≈ 97 ms, 0 errors. `adaptive/quality_first` sends standard traffic to the large model until the queue estimate crosses the deadline, so it runs right at the edge (p99 1.94 s vs 2 s deadline, 114 errors). `always_large` loses 828 standard requests. **The adaptive router showed no advantage over the simple static policy on any measured metric.** The large model's "quality" is unmeasured (simulated backend), so I made `small_first` the default. The router's remaining value is failover when a backend's breaker opens and deadline-based fallback, both covered by tests, not by this experiment. The first run of this experiment also exposed a cold-start trap (always_large rejected 100% of realtime because the cold estimate equalled the deadline), now fixed; that earlier run is kept in `results/experiments_routing_v1/`.

**D — overload (500 rps offered, far above capacity).** Error classes only (runs are invalid for latency): see table. The point is what *kind* of failure each system produces.

## Discarded / superseded runs (kept on purpose)
- `experiments_confounded/`: first noisy-neighbour design offered 270 rps and saturated the whole 2-vCPU machine, starving the load generator. It measured the box, not isolation.
- `experiments_isolation_precommit/`: B runs made before the cold-start fix commit; superseded by the rerun on a clean commit.
- `experiments_routing_v1/`: C runs before the cold-start fix.

## Soak, attempt 1 (results/soak_attempt1) — what a soak is for
30 min at 80 rps, API + 2 separate model servers + persistence worker. Marked **invalid**: client latency grew and the generator fell 215 s behind. What it showed:
- **Stability held:** API RSS +21 MB/h, persistence RSS flat, 27 Postgres connections throughout, outbox backlog / active reservations / stream pending bounded. 138,380 requests reconciled exactly (client = Postgres = Prometheus = ledger = analytics), 0 left non-terminal.
- **Two real bugs:** (1) the persistence worker's blocking `XREADGROUP` (500 ms) used a 500 ms socket timeout → 3,073 TimeoutErrors; (2) all loop steps shared one try-block and the reconciler only ran every 10th *successful* loop, so failing stream reads also stopped reservation reconciliation. Both fixed with regression tests.
- **Slow commits:** reserve averaged 116 ms (vs 3 ms normally) and the 256-request global cap rejected 5,143 requests. A fresh 40 s probe at the same load and architecture was valid with reserve = 3.3 ms; sampled Postgres waits were dominated by `IO:WALSync` (commit fsync), with some row-lock waits. **Possible cause, not confirmed:** slow cloud-disk fsync during that period, amplified because every request updates its tenant's single billing-period row (3 tenants ⇒ 3 hot rows, so one slow commit stalls the whole tenant). Attempt 2 records WAL fsync time and lock waits every 5 s to test this.

## Soak, attempt 2 (results/soak) — after the fixes, with WAL/lock instrumentation
Same load (80 rps: realtime 15, standard 40, batch 25), same architecture, 30 min. **Valid.** 143,538 requests, 100% success, 0 5xx, 100% deadline-meeting goodput in every tier (p99: realtime 74 ms, standard 114 ms, batch 187 ms), generator lag p99 2 ms. API RSS +4 MB/h, persistence RSS +1 MB/h, outbox backlog/reservations flat, 0 persistence-step errors, exact five-way reconciliation. Commit fsync p50 0.42 ms / p95 0.69 ms; reserve 3.3 ms, complete 3.7 ms.
**Attempt 1's slowdown remains unexplained.** It had no fsync instrumentation, so the slow-disk hypothesis cannot be confirmed after the fact; if it recurs, the monitor now records `wal_sync_ms_total`, `pg_io_waits` and `pg_lock_waits`. The per-tenant billing row is a real serialisation point by design (one row per tenant per month); sharded/striped counters are the known fix if a single tenant needs more than ~1/commit-latency writes per second.


## Current V2 (results/experiments)

<!-- generated by benchmarks/aggregate.py from results/experiments; do not edit by hand -->
Hardware for every run below: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 vCPU, Linux (fingerprint `8513ff5e9621b88c`). Load generator, API, Postgres, Redis and persistence worker share the same machine. Not comparable to the original M3 numbers.

### A — capacity sweep (no inference work)

| system | offered rps | success rps | success rate | p50 ms | p95 ms | p99 ms | 5xx | conn err | top errors | valid | recon |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V0 (reconstructed) | 99.1 | 99.1 | 1.0000 | 8.7 | 16.9 | 25.5 | 0 | 0 | — | ✅ | — |
| V0 (reconstructed) | 199.1 | 199.1 | 1.0000 | 16.0 | 50.8 | 85.2 | 0 | 0 | — | ✅ | — |
| V0 (reconstructed) | 299.4 | 294.8 | 0.9846 | 17,501.2 | 40,197.1 | 49,740.3 | 117 | 21 | 500:http_500×117, -1:ReadError×21 | ❌ generator dispatch lag p99 20070.6 ms >= 50 ms | — |
| V1 (Redis-buffered) | 99.1 | 99.1 | 1.0000 | 5.5 | 10.3 | 15.5 | 0 | 0 | — | ✅ | — |
| V1 (Redis-buffered) | 149.0 | 149.0 | 1.0000 | 5.8 | 13.4 | 20.5 | 0 | 0 | — | ✅ | — |
| V1 (Redis-buffered) | 199.1 | 199.1 | 1.0000 | 6.8 | 17.7 | 42.1 | 0 | 0 | — | ✅ | — |
| V1 (Redis-buffered) | 248.7 | 248.7 | 1.0000 | 7.9 | 25.5 | 49.8 | 0 | 0 | — | ✅ | — |
| V1 (Redis-buffered) | 299.4 | 299.4 | 1.0000 | 9.8 | 39.0 | 91.9 | 0 | 0 | — | ✅ | — |
| V1 (Redis-buffered) | 399.3 | 399.1 | 0.9996 | 19,228.2 | 37,998.7 | 45,804.8 | 5 | 0 | 500:http_500×5 | ❌ generator dispatch lag p99 25278.2 ms >= 50 ms | — |
| V2 noop | 99.1 | 99.1 | 1.0000 | 9.8 | 22.3 | 35.2 | 0 | 0 | — | ✅ | ✅ |
| V2 noop | 149.0 | 149.0 | 1.0000 | 11.4 | 35.1 | 77.1 | 0 | 0 | — | ✅ | ✅ |
| V2 noop | 199.1 | 199.1 | 1.0000 | 13.5 | 69.0 | 169.3 | 0 | 0 | — | ✅ | ✅ |
| V2 noop | 248.7 | 233.7 | 0.9397 | 14,836.7 | 42,415.3 | 53,663.2 | 68 | 0 | 429:limit_global_concurrency×382, 504:deadline_expired_in_queue×68 | ❌ generator dispatch lag p99 18450.2 ms >= 50 ms | ✅ |

### R — repeatability

| system | n | success rps mean ± sd | p50 ms mean ± sd | p95 ms mean ± sd | p99 ms mean ± sd | p99 CV | 5xx total |
|---|---|---|---|---|---|---|---|
| R_v1_rps100 | 5 | 100.2 ± 1.0 | 5.8 ± 0.4 | 11.0 ± 1.0 | 16.6 ± 1.6 | 0.09 | 0 |
| R_v2noop_rps100 | 5 | 100.2 ± 1.0 | 8.4 ± 0.7 | 18.1 ± 2.3 | 28.8 ± 9.1 | 0.32 | 0 |

### B — noisy neighbour

| config | tier | offered rps | success rps | goodput rps (≤deadline) | p50 ms | p95 ms | p99 ms | rejected (429/402) | 5xx/503/504 | models | valid | recon |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B1_fifo_noprotection | realtime | 15.0 | 4.7 | 0.4 | 28,192.2 | 59,728.7 | 71,450.8 | 0 | 411 | {'small': 188} | ❌ | ✅ |
| B1_fifo_noprotection | batch | 139.4 | 135.7 | 135.7 | 22,381.6 | 59,603.1 | 69,254.9 | 0 | 149 | {'small': 5429} | ❌ | ✅ |
| B2_fifo_ratelimit | realtime | 15.0 | 14.1 | 14.0 | 70.2 | 270.7 | 385.5 | 0 | 35 | {'small': 564} | ✅ | ✅ |
| B2_fifo_ratelimit | batch | 139.4 | 92.1 | 92.1 | 126.2 | 531.7 | 737.1 | 1893 | 0 | {'small': 3685} | ✅ | ✅ |
| B3_fifo_rate_concurrency | realtime | 15.0 | 15.0 | 15.0 | 34.4 | 79.9 | 108.6 | 0 | 0 | {'small': 599} | ✅ | ✅ |
| B3_fifo_rate_concurrency | batch | 139.4 | 41.5 | 41.5 | 87.2 | 151.5 | 190.7 | 3917 | 0 | {'small': 1661} | ✅ | ✅ |
| B4_tiered_full | realtime | 15.0 | 15.0 | 15.0 | 32.2 | 49.9 | 67.1 | 0 | 0 | {'small': 599} | ✅ | ✅ |
| B4_tiered_full | batch | 139.4 | 37.8 | 37.8 | 92.0 | 184.1 | 230.1 | 4066 | 0 | {'small': 1512} | ✅ | ✅ |

### C — routing ablation

| config | tier | offered rps | success rps | goodput rps (≤deadline) | p50 ms | p95 ms | p99 ms | rejected (429/402) | 5xx/503/504 | models | valid | recon |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C_route_adaptive_quality_first | realtime | 19.9 | 19.9 | 19.9 | 31.3 | 49.8 | 59.1 | 0 | 0 | {'small': 797} | ✅ | ✅ |
| C_route_adaptive_quality_first | standard | 59.8 | 56.9 | 56.9 | 1,004.3 | 1,894.3 | 1,944.3 | 0 | 114 | {'large': 1761, 'small': 515} | ✅ | ✅ |
| C_route_adaptive_small_first | realtime | 19.9 | 19.9 | 19.9 | 30.8 | 49.3 | 66.2 | 0 | 0 | {'small': 797} | ✅ | ✅ |
| C_route_adaptive_small_first | standard | 59.8 | 59.8 | 59.8 | 47.9 | 81.2 | 98.7 | 0 | 0 | {'small': 2390} | ✅ | ✅ |
| C_route_always_large | realtime | 19.9 | 18.0 | 18.0 | 68.7 | 121.0 | 153.8 | 0 | 77 | {'large': 720} | ✅ | ✅ |
| C_route_always_large | standard | 59.8 | 39.0 | 38.9 | 1,800.1 | 1,958.7 | 1,987.0 | 0 | 828 | {'large': 1562} | ✅ | ✅ |
| C_route_always_small | realtime | 19.9 | 19.9 | 19.9 | 31.5 | 50.5 | 61.1 | 0 | 0 | {'small': 797} | ✅ | ✅ |
| C_route_always_small | standard | 59.8 | 59.8 | 59.8 | 48.5 | 81.2 | 96.4 | 0 | 0 | {'small': 2390} | ✅ | ✅ |

### D — overload

| config | tier | offered rps | success rps | goodput rps (≤deadline) | p50 ms | p95 ms | p99 ms | rejected (429/402) | 5xx/503/504 | models | valid | recon |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D_v1_overload | realtime | 99.1 | 98.6 | 0.9 | 34,635.3 | 58,132.8 | 65,055.1 | 0 | 14 | {'small': 2957} | ❌ | — |
| D_v1_overload | standard | 250.7 | 249.0 | 6.3 | 33,945.5 | 58,671.1 | 65,738.5 | 0 | 50 | {'small': 7469} | ❌ | — |
| D_v1_overload | batch | 151.4 | 150.7 | 150.7 | 33,560.4 | 59,188.0 | 65,483.0 | 0 | 20 | {'small': 4520} | ❌ | — |
| D_v2noop_overload | realtime | 99.1 | 98.5 | 0.3 | 43,813.1 | 75,637.0 | 84,149.7 | 0 | 17 | {'small': 2955} | ❌ | ✅ |
| D_v2noop_overload | standard | 250.7 | 250.7 | 3.1 | 44,040.9 | 76,593.2 | 84,414.6 | 0 | 0 | {'small': 7522} | ❌ | ✅ |
| D_v2noop_overload | batch | 151.4 | 151.4 | 151.4 | 43,722.5 | 77,829.7 | 84,752.8 | 0 | 0 | {'small': 4542} | ❌ | ✅ |


## V2 after one-round-trip transactions, before pre-ping/middleware fix (results/experiments_opt1)

<!-- generated by benchmarks/aggregate.py from results/experiments_opt1; do not edit by hand -->
Hardware for every run below: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 vCPU, Linux (fingerprint `8513ff5e9621b88c`). Load generator, API, Postgres, Redis and persistence worker share the same machine. Not comparable to the original M3 numbers.

### A — capacity sweep (no inference work)

| system | offered rps | success rps | success rate | p50 ms | p95 ms | p99 ms | 5xx | conn err | top errors | valid | recon |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V2 noop | 99.1 | 99.1 | 1.0000 | 11.2 | 28.0 | 54.8 | 0 | 0 | — | ✅ | ✅ |
| V2 noop | 149.0 | 149.0 | 1.0000 | 15.3 | 54.3 | 95.0 | 0 | 0 | — | ✅ | ✅ |
| V2 noop | 199.1 | 173.9 | 0.8733 | 11,095.2 | 27,773.4 | 33,689.7 | 112 | 0 | 429:limit_global_concurrency×645, 504:deadline_expired_in_queue×100, 503:ledger_unavailable×11 | ❌ generator dispatch lag p99 9135.2 ms >= 50 ms | ✅ |
| V2 noop | 248.7 | 238.1 | 0.9573 | 25,491.5 | 55,605.3 | 65,819.4 | 95 | 0 | 429:limit_global_concurrency×224, 504:deadline_expired_in_queue×95 | ❌ generator dispatch lag p99 27255.5 ms >= 50 ms | ✅ |
| V2 noop | 299.4 | 277.6 | 0.9273 | 41,883.6 | 69,928.4 | 79,500.5 | 149 | 0 | 429:limit_global_concurrency×504, 504:deadline_expired_in_queue×135, 503:ledger_unavailable×14 | ❌ generator dispatch lag p99 50627.0 ms >= 50 ms | ✅ |


## V2 first version (before profiling-driven changes) (results/experiments_pre_opt)

<!-- generated by benchmarks/aggregate.py from results/experiments_pre_opt; do not edit by hand -->
Hardware for every run below: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 vCPU, Linux (fingerprint `8513ff5e9621b88c`). Load generator, API, Postgres, Redis and persistence worker share the same machine. Not comparable to the original M3 numbers.

### A — capacity sweep (no inference work)

| system | offered rps | success rps | success rate | p50 ms | p95 ms | p99 ms | 5xx | conn err | top errors | valid | recon |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V2 noop | 99.1 | 99.1 | 1.0000 | 13.2 | 35.6 | 86.8 | 0 | 0 | — | ✅ | ✅ |
| V2 noop | 199.1 | 178.3 | 0.8955 | 16,976.2 | 48,276.0 | 56,829.1 | 270 | 0 | 429:limit_global_concurrency×354, 504:deadline_expired_in_queue×270 | ❌ generator dispatch lag p99 16975.5 ms >= 50 ms | ✅ |
| V2 noop | 299.4 | 273.8 | 0.9146 | 48,237.7 | 92,598.7 | 103,826.3 | 326 | 0 | 429:limit_global_concurrency×441, 504:deadline_expired_in_queue×325, 500:internal_error×1 | ❌ generator dispatch lag p99 64339.6 ms >= 50 ms | ✅ |


## Discarded: noisy-neighbour v1 design saturated the whole machine (results/experiments_confounded)

<!-- generated by benchmarks/aggregate.py from results/experiments_confounded; do not edit by hand -->
Hardware for every run below: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 vCPU, Linux (fingerprint `8513ff5e9621b88c`). Load generator, API, Postgres, Redis and persistence worker share the same machine. Not comparable to the original M3 numbers.

### B — noisy neighbour

| config | tier | offered rps | success rps | goodput rps (≤deadline) | p50 ms | p95 ms | p99 ms | rejected (429/402) | 5xx/503/504 | models | valid | recon |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B1_fifo_noprotection | realtime | 19.9 | 14.7 | 0.6 | 39,579.6 | 87,610.4 | 95,094.6 | 0 | 210 | {'small': 587} | ❌ | ✅ |
| B1_fifo_noprotection | batch | 249.8 | 249.8 | 249.8 | 34,849.7 | 88,777.5 | 99,898.6 | 0 | 0 | {'small': 9993} | ❌ | ✅ |


## Query performance vs table size (results/db_scale)

EXPLAIN (ANALYZE, BUFFERS), median of 3, synthetic data (1,000 tenants, 30 days).

| query | 100,000 before → after (ms) | 1,000,000 before → after (ms) | 10,000,000 before → after (ms) | plan after (largest) |
|---|---|---|---|---|
| tenant_usage_month | 0.03 → **0.04** | 0.05 → **0.05** | 0.30 → **0.46** | Aggregate / Bitmap Heap Scan on request_events / Bitmap Index Scan using ix_req_tenant_received |
| tenant_recent_100 | 0.10 → **0.10** | 0.08 → **0.08** | 0.05 → **0.05** | Limit / Index Scan on request_events using ix_req_tenant_received |
| idempotency_lookup | 0.01 → **0.01** | 0.03 → **0.01** | 0.01 → **0.01** | Index Scan on request_events using uq_req_idem |
| slo_last_hour_by_tier | 8.49 → **0.07** | 68.96 → **0.58** | 514.24 → **4.87** | Aggregate / Sort / Index Scan on request_events using ix_req_received |
| nonterminal_requests | 0.03 → **0.03** | 0.96 → **0.82** | 14.17 → **20.50** | Aggregate / Index Only Scan on request_events using ix_req_nonterminal |
| reconciler_expired_reservations | 0.06 → **0.04** | 0.57 → **0.42** | 0.37 → **0.44** | Limit / Index Scan on budget_reservations using ix_resv_active_expiry |
| outbox_unpublished | 0.00 → **0.00** | 0.01 → **0.00** | 0.00 → **0.01** | Limit / Index Only Scan on outbox_events using ix_outbox_unpublished |
| recon_terminal_missing_outbox | 44.78 → **45.69** | 466.73 → **444.25** | 4,840.76 → **5,678.66** | Aggregate / Gather / Aggregate |
| recon_missing_outbox_last_hour | — → **0.26** | — → **3.58** | — → **35.91** | Aggregate / Gather / Aggregate |
| recon_settled_vs_ledger | 16.01 → **16.71** | 117.04 → **102.24** | 937.41 → **856.41** | Aggregate / Hash Join / Seq Scan on tenant_billing_periods |

Table sizes (MB, incl. indexes) after: 100,000: request_events 29.1, outbox_events 22.4, request_ledger 16.3, budget_reservations 11.8; 1,000,000: request_events 281.3, outbox_events 237.0, request_ledger 159.3, budget_reservations 117.8; 10,000,000: request_events 2998.3, outbox_events 2520.4, request_ledger 1708.9, budget_reservations 1309.6

before: commit `2d8f79527c` schema 0003_trace (head); after: commit `b22be81cd1` schema 0004_scale (head)

## Histogram-estimated vs exact percentiles (results/histogram_error)

Same observations bucketed with V2's buckets and with V1's [50, 100, 200, …] ms buckets.

| run | n | p50 exact / V2 err / V1 err | p95 exact / V2 err / V1 err | p99 exact / V2 err / V1 err |
|---|---|---|---|---|
| 20261201T190155Z_A_v2noop_rps100 | 2972 | 3.19 ms / +16.4% / +682.8% | 8.57 ms / +10.3% / +454.3% | 14.72 ms / +1.0% / +236.3% |
| 20261201T190231Z_A_v2noop_rps150 | 4471 | 3.84 ms / +8.7% / +553.2% | 14.32 ms / +0.3% / +232.9% | 33.39 ms / +0.3% / +48.7% |
| 20261201T190306Z_A_v2noop_rps200 | 5973 | 4.28 ms / +6.0% / +497.2% | 28.51 ms / +0.7% / +70.4% | 95.49 ms / +1.0% / +2.2% |
| 20261201T190340Z_A_v2noop_rps250 | 7012 | 7.56 ms / +6.9% / +299.8% | 368.67 ms / +0.8% / +4.3% | 1055.81 ms / +7.4% / +7.4% |
| 20261201T192254Z_C_route_always_small | 3187 | 35.85 ms / +3.0% / -9.7% | 69.95 ms / +3.6% / +28.1% | 85.56 ms / +9.7% / +15.2% |

## Investigator evaluation — held-out (seeds 21/22, generated AFTER the fixes)

**11/11**

| scenario | expected | got | classes | pass |
|---|---|---|---|---|
| baseline_repeat | None / no_regression_or_noise | None (no_regression) | NOTE, OBSERVED | ✅ |
| redis_slowdown | redis_latency / CONFIRMED_CAUSE | redis_latency (ok) | CONFIRMED_CAUSE, OBSERVED | ✅ |
| db_slowdown | postgres_latency / CONFIRMED_CAUSE | postgres_latency (ok) | CONFIRMED_CAUSE, OBSERVED | ✅ |
| db_pool_exhaustion | postgres_latency / POSSIBLE_CAUSE | postgres_latency (ok) | OBSERVED, POSSIBLE_CAUSE | ✅ |
| model_slowdown | model_slowdown / CONFIRMED_CAUSE | model_slowdown (ok) | CONFIRMED_CAUSE, OBSERVED | ✅ |
| unrelated_change | model_slowdown / POSSIBLE_CAUSE | model_slowdown (ok) | OBSERVED, POSSIBLE_CAUSE | ✅ |
| worker_loss | reduced_capacity / None | reduced_capacity (ok) | OBSERVED, POSSIBLE_CAUSE | ✅ |
| batch_overload | overload / None | overload (ok) | NOTE, OBSERVED, POSSIBLE_CAUSE | ✅ |
| missing_telemetry | None / INSUFFICIENT_EVIDENCE | None (insufficient_evidence) | INSUFFICIENT_EVIDENCE | ✅ |
| malicious_logs | redis_latency / None | redis_latency (ok) | CONFIRMED_CAUSE, NOTE, OBSERVED | ✅ |
| thermal_synthetic | thermal / None | model_slowdown (ok) | CONFIRMED_CAUSE, OBSERVED, POSSIBLE_CAUSE | ✅ |

## Investigator evaluation — development set (after fixes; eval v1 on this set scored 9/11)

**11/11**

| scenario | expected | got | classes | pass |
|---|---|---|---|---|
| baseline_repeat | None / no_regression_or_noise | None (no_regression) | NOTE, OBSERVED | ✅ |
| redis_slowdown | redis_latency / CONFIRMED_CAUSE | redis_latency (ok) | CONFIRMED_CAUSE, OBSERVED | ✅ |
| db_slowdown | postgres_latency / CONFIRMED_CAUSE | postgres_latency (ok) | CONFIRMED_CAUSE, OBSERVED | ✅ |
| db_pool_exhaustion | postgres_latency / POSSIBLE_CAUSE | postgres_latency (ok) | OBSERVED, POSSIBLE_CAUSE | ✅ |
| model_slowdown | model_slowdown / CONFIRMED_CAUSE | model_slowdown (ok) | CONFIRMED_CAUSE, OBSERVED | ✅ |
| unrelated_change | model_slowdown / POSSIBLE_CAUSE | model_slowdown (ok) | OBSERVED, POSSIBLE_CAUSE | ✅ |
| worker_loss | reduced_capacity / None | reduced_capacity (ok) | OBSERVED, POSSIBLE_CAUSE | ✅ |
| batch_overload | overload / None | overload (ok) | NOTE, OBSERVED, POSSIBLE_CAUSE | ✅ |
| missing_telemetry | None / INSUFFICIENT_EVIDENCE | None (insufficient_evidence) | INSUFFICIENT_EVIDENCE | ✅ |
| malicious_logs | redis_latency / None | redis_latency (ok) | CONFIRMED_CAUSE, NOTE, OBSERVED | ✅ |
| thermal_synthetic | thermal / None | model_slowdown (ok) | CONFIRMED_CAUSE, OBSERVED, POSSIBLE_CAUSE | ✅ |

## Crash drill (SIGKILL one API worker mid-load) (results/crash_drill)

<!-- generated by benchmarks/aggregate.py from results/crash_drill; do not edit by hand -->
Hardware for every run below: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 vCPU, Linux (fingerprint `8513ff5e9621b88c`). Load generator, API, Postgres, Redis and persistence worker share the same machine. Not comparable to the original M3 numbers.


`20261202T061236Z_crash_drill_sigkill_worker/crash_drill.json`:
```json
{"killed_pid": 1982, "at_s": 10.0, "workers_before": 4}
```

`20261202T061236Z_crash_drill_sigkill_worker/stability.json`:
```json
{
 "api_rss_mb": {
  "first_third_mean": 399.74,
  "last_third_mean": 402.58,
  "max": 402.6,
  "slope_per_hour": 475.5
 },
 "persistence_rss_mb": {
  "first_third_mean": 77.06,
  "last_third_mean": 77.78,
  "max": 77.8,
  "slope_per_hour": 115.3
 },
 "postgres_rss_mb": {
  "first_third_mean": 613.8,
  "last_third_mean": 720.88,
  "max": 723.7,
  "slope_per_hour": 17280.34
 },
 "pg_connections": {
  "first_third_mean": 14.0,
  "last_third_mean": 15.0,
  "max": 15.0,
  "slope_per_hour": 158.64
 },
 "outbox_backlog": {
  "first_third_mean": 16.4,
  "last_third_mean": 11.8,
  "max": 37.0,
  "slope_per_hour": -1431.04
 },
 "active_reservations": {
  "first_third_mean": 1.2,
  "last_third_mean": 1.4,
  "max": 6.0,
  "slope_per_hour": -87.47
 },
 "nonterminal_requests": {
  "first_third_mean": 1.0,
  "last_third_mean": 1.4,
  "max": 6.0,
  "slope_per_hour": -63.72
 },
 "stream_pending": {
  "first_third_mean": 0.0,
  "last_third_mean": 0.0,
  "max": 0.0,
  "slope_per_hour": 0
 },
 "stable": true
}
```

`20261202T061423Z_crash_drill_inflight/crash_drill.json`:
```json
{"killed_pid": 2162, "at_s": 10.0, "workers_before": 4}
```

`20261202T061423Z_crash_drill_inflight/stability.json`:
```json
{
 "api_rss_mb": {
  "first_third_mean": 400.22,
  "last_third_mean": 403.28,
  "max": 403.3,
  "slope_per_hour": 502.17
 },
 "persistence_rss_mb": {
  "first_third_mean": 77.06,
  "last_third_mean": 77.56,
  "max": 77.6,
  "slope_per_hour": 82.09
 },
 "postgres_rss_mb": {
  "first_third_mean": 653.12,
  "last_third_mean": 760.12,
  "max": 763.0,
  "slope_per_hour": 17055.33
 },
 "pg_connections": {
  "first_third_mean": 15.6,
  "last_third_mean": 17.0,
  "max": 17.0,
  "slope_per_hour": 223.76
 },
 "outbox_backlog": {
  "first_third_mean": 9.0,
  "last_third_mean": 2.8,
  "max": 23.0,
  "slope_per_hour": -868.5
 },
 "active_reservations": {
  "first_third_mean": 14.4,
  "last_third_mean": 7.8,
  "max": 24.0,
  "slope_per_hour": -1319.89
 },
 "nonterminal_requests": {
  "first_third_mean": 14.4,
  "last_third_mean": 7.8,
  "max": 24.0,
  "slope_per_hour": -1319.89
 },
 "stream_pending": {
  "first_third_mean": 0.0,
  "last_third_mean": 0.0,
  "max": 0.0,
  "slope_per_hour": 0
 },
 "stable": true
}
```

## Soak attempt 2 (valid) (results/soak)

<!-- generated by benchmarks/aggregate.py from results/soak; do not edit by hand -->
Hardware for every run below: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 vCPU, Linux (fingerprint `8513ff5e9621b88c`). Load generator, API, Postgres, Redis and persistence worker share the same machine. Not comparable to the original M3 numbers.


`20261202T070455Z_soak_30min_model_servers_v2/stability.json`:
```json
{
 "api_rss_mb": {
  "first_third_mean": 443.38,
  "last_third_mean": 444.5,
  "max": 445.3,
  "slope_per_hour": 4.2
 },
 "persistence_rss_mb": {
  "first_third_mean": 78.6,
  "last_third_mean": 78.91,
  "max": 79.3,
  "slope_per_hour": 1.22
 },
 "postgres_rss_mb": {
  "first_third_mean": 3154.55,
  "last_third_mean": 3651.66,
  "max": 3828.1,
  "slope_per_hour": 1886.36
 },
 "pg_connections": {
  "first_third_mean": 25.48,
  "last_third_mean": 27.0,
  "max": 28.0,
  "slope_per_hour": 5.46
 },
 "outbox_backlog": {
  "first_third_mean": 18.24,
  "last_third_mean": 18.93,
  "max": 48.0,
  "slope_per_hour": 0.13
 },
 "active_reservations": {
  "first_third_mean": 4.52,
  "last_third_mean": 4.11,
  "max": 12.0,
  "slope_per_hour": -1.79
 },
 "nonterminal_requests": {
  "first_third_mean": 4.46,
  "last_third_mean": 4.12,
  "max": 12.0,
  "slope_per_hour": -1.57
 },
 "stream_pending": {
  "first_third_mean": 0.63,
  "last_third_mean": 2.02,
  "max": 64.0,
  "slope_per_hour": 4.92
 },
 "stable": true
}
```

## Soak attempt 1 (invalid; found 2 bugs) (results/soak_attempt1)

<!-- generated by benchmarks/aggregate.py from results/soak_attempt1; do not edit by hand -->
Hardware for every run below: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 vCPU, Linux (fingerprint `8513ff5e9621b88c`). Load generator, API, Postgres, Redis and persistence worker share the same machine. Not comparable to the original M3 numbers.


`20261202T062609Z_soak_30min_model_servers/stability.json`:
```json
{
 "api_rss_mb": {
  "first_third_mean": 480.78,
  "last_third_mean": 487.35,
  "max": 488.2,
  "slope_per_hour": 21.15
 },
 "persistence_rss_mb": {
  "first_third_mean": 78.52,
  "last_third_mean": 79.26,
  "max": 79.4,
  "slope_per_hour": 2.4
 },
 "postgres_rss_mb": {
  "first_third_mean": 3153.13,
  "last_third_mean": 3392.92,
  "max": 3831.6,
  "slope_per_hour": 918.15
 },
 "pg_connections": {
  "first_third_mean": 27.0,
  "last_third_mean": 27.02,
  "max": 28.0,
  "slope_per_hour": 0.06
 },
 "outbox_backlog": {
  "first_third_mean": 23.08,
  "last_third_mean": 16.45,
  "max": 121.0,
  "slope_per_hour": -16.52
 },
 "active_reservations": {
  "first_third_mean": 14.4,
  "last_third_mean": 9.14,
  "max": 168.0,
  "slope_per_hour": -14.71
 },
 "nonterminal_requests": {
  "first_third_mean": 14.38,
  "last_third_mean": 9.17,
  "max": 167.0,
  "slope_per_hour": -14.59
 },
 "stream_pending": {
  "first_third_mean": 3.34,
  "last_third_mean": 2.17,
  "max": 109.0,
  "slope_per_hour": -4.12
 },
 "stable": true
}
```

## Disaster-recovery drill (results/restore_drill)

passed: **True** · backup 0.067 s (574,453 bytes) · restore (measured RTO) 0.111 s · rows: 7,855

- ✅ counts_equal: True
- ✅ ledger_hash_equal: True
- ✅ period_balances_equal: True
- ✅ invariants_hold: True
- ℹ️ schema_version: 0004_scale
- ✅ api_ready_on_restored_db: True
- ✅ inference_after_restore: True
- ✅ inference_after_redis_flush: True
- ✅ ledger_reconciles_after_restore_and_redis_loss: True
- ✅ persistence_recovers_after_redis_loss: True
- ✅ redis_restart_stream_preserved: True

RPO: Postgres: data since the last pg_dump (no WAL archiving configured on this single node). Redis stream: <=1 s with appendfsync=everysec on crash; outcomes are also in Postgres.

## Quality evaluation (results/quality/tiny_random_model_pipeline_check)

> PIPELINE CHECK ONLY: both 'models' are the same tiny random-weight fixture; scores are meaningless

suite slaforge-quality-v1 (50 items, sha256 `6f6462d50589`) · decision: `no_significant_quality_gain__prefer_small`
