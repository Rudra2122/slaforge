# SLAForge

A multi-tenant inference gateway I built to learn what it actually takes to give tenants latency deadlines and *correct* billing at the same time: deadline-aware admission, a bounded tenant-aware scheduler, a feasibility router, and a Postgres ledger that doesn't lose or double-count money when things crash.

This is V2. V1 claimed more than it could prove. I rebuilt it, wrote tests against real Postgres and Redis, and every number below comes from an artifact in `results/`.

> **Where the numbers come from:** the gateway/ledger results (V0 vs V1 vs V2, noisy neighbour, routing ablation) were measured on a 2-vCPU Linux sandbox with simulated or no-op models. The real-model results (Qwen 0.5B/1.5B latency, the preemption fix, quality, power, thermal, the 3-hour soak) were measured on my MacBook Air M3 → [M3_RESULTS](docs/M3_RESULTS.md). What's still not proven: [REMAINING_LIMITATIONS](docs/REMAINING_LIMITATIONS.md).

---

## What V1 got wrong (and how I found out)

V1 reported **558 req/s, p95 28 ms, zero SLA breaches**. When I went back through it:

- **The 500s were connection exhaustion.** I re-ran V1 with server logs. Every HTTP 500 was Postgres `FATAL: sorry, too many clients already`: 4 workers × (pool 20 + overflow 40) = 240 connections against `max_connections=100`. The README said "the hot path touches PostgreSQL zero times", but the auth *cache hit* still ran a DB query. → [ROOT_CAUSE_ANALYSIS](docs/ROOT_CAUSE_ANALYSIS.md)
- **"Zero SLA breaches" was true by construction.** The mock models *returned* `latency_ms=5.0` / `15.0`, and that's what the SLA check compared against.
- **The rate limiter was commented out**, and it wasn't a token bucket anyway (it was a sliding-window log that counted rejected requests).
- **Money could disappear.** The flusher did `RPOP` and `GETDEL` *before* the Postgres commit, and cost updates ran inside `except: pass`.
- **Anyone could create tenants or read any tenant's API key** by id.
- **The four test files were empty**, and the CI gate turned a missing p95 into `0` and passed.
- Smaller ones: the README and CSV disagreed (558 vs 553 req/s); the `.gitignore` was a pasted shell heredoc that ignored `results/`; workers raced on `CREATE TYPE` at boot.

V1 is preserved at tag `v1-baseline`. V0 (synchronous writes) isn't in any history, so `v0-reconstructed` is my reconstruction and is labelled as such.

## Architecture (V2)

```
client ─► auth (digest-keyed versioned cache, 0 DB queries on hit)
       ─► validation (tenant max_tokens, context = input + max_output ≤ limit, no silent truncation)
       ─► feasibility router  T̂ = queue + p95_exec(model, in/out bucket) × margin ≤ remaining deadline
                              (default small_first; large only as deadline/health fallback — see experiment C)
       ─► Redis Lua admission  (rate bucket + token bucket + tenant & global concurrency lease, all-or-nothing)
       ─► Postgres reserve     (1 round trip: request_events + conditional period UPDATE + reservation)
       ─► per-model scheduler  (reserved realtime slots, strict realtime priority, DRR standard:batch = 3:1,
                                bounded queues, expire-if-infeasible)
       ─► backend              (noop | simulated | real; latency measured by the caller, never self-reported)
       ─► Postgres complete    (1 round trip, fenced by lease_token: terminal state + ledger + settle +
                                release + sla_breach + outbox)
persistence worker: outbox ─► Redis Stream ─► consumer group ─► request_analytics (idempotent) ; XAUTOCLAIM ;
                    dead-letter ; reconciler expires abandoned reservations
```

Invariants (all tested): `settled + reserved ≤ budget` (a DB `CHECK`), a request is charged at most once (`UNIQUE` + fencing), and every admitted request reaches exactly one terminal state. → [CONSISTENCY_MODEL](docs/CONSISTENCY_MODEL.md), [SLA_CONTRACTS](docs/SLA_CONTRACTS.md)

## Results on my M3 (real Qwen models)

The first real-model run on my laptop succeeded on **1.5 %** of requests. The workload I'd tuned on the simulated backend asked Qwen 0.5B for 64 tokens in 400 ms; it does about 75 tokens/s on the M3. I sized the workload to the hardware (realtime 16 tokens, standard 64) instead of loosening the deadlines, and then found a real bug.

**The reserved realtime slot did nothing.** Realtime success was 71 % with one slot and *exactly* 71 % with a slot reserved for realtime. I ruled things out one at a time: it wasn't the long prompt (failures on 4 of 5 prompts), realtime alone got 93 %, and realtime requests that overlapped a running standard request failed 67 % of the time vs 15 % without. The cause was in my backend: all generation ran on **one thread**, so the reserved slot let a realtime request start and then it waited behind the whole ~900 ms standard generation. The scheduler's priority stopped at the slot.

The fix is a priority gate on the GPU: one generation uses it at a time, and after every decoded token a lower tier hands over if a higher tier is waiting. Same seed, same workload, one flag:

| `PREEMPT_POLICY` | realtime success | realtime p95 | standard success | standard p95 |
|---|---|---|---|---|
| `none` (old) | 67.9 % | 387 ms | 98.1 % | 1,612 ms |
| `token` | **87.5 %** | 328 ms | 96.2 % | 1,627 ms |

Over **30 minutes** (1,049 requests) with the fix: realtime **94.6 %** (p95 347 ms), standard 96.1 %, which matches realtime running alone. No thermal degradation (pressure stayed Nominal, p95 improved late in the run). Energy: **3.5 J per SLA-compliant request, 88 mJ per delivered token** (SoC power from powermetrics, not wall power).

**Is the 1.5B model worth it?** On a 50-item eval it scores +0.16 higher (95 % CI +0.04 to +0.28), almost all from code and math. But its median latency is 4.5 s, over the 2 s standard deadline, so I kept `small_first`. The quality win only matters where the deadline allows it.

**3-hour soak** (simulated models, 80 rps): 863,015 requests, 100 % success, p99 156 ms, zero errors, exact reconciliation.

Full tables, run folders and caveats: [M3_RESULTS](docs/M3_RESULTS.md). Root cause write-up: [ROOT_CAUSE_ANALYSIS](docs/ROOT_CAUSE_ANALYSIS.md) Finding 4.

## Results (gateway and ledger)

> I first measured these on a 2-vCPU Linux sandbox, then reran everything on my M3 ([M3_RESULTS §6](docs/M3_RESULTS.md)). On the M3 my load generator ran out of CPU before the servers did, so I made it multi-process and taught it to tell "generator behind" from "server saturated". With that, the sandbox story holds at ~3× the load: **V1 saturates at ~1,000 rps with HTTP 500s; V2 at ~800 rps with 429 load shedding and zero 500s** (also at 1,500 rps, where V1 returned 6,927 × 500). Two things V2 does *not* do well under total overload: ~11 % of requests failed at the connection level, and realtime goodput was worse than V1's, because tier priority only kicks in after auth/admission. Below the knee V2 costs ~2 ms p50 / ~4 ms p99 vs V1. Also measured: latency *falls* as load rises on the M3 because macOS keeps light work on the efficiency cores (performance cores at 70 MHz at 50 rps, 2.4 GHz at 200 rps).

Sandbox numbers: same machine, same open-loop Poisson workload (tier mix 20/50/30), 30 s per point. Latency is client-side, measured from the *intended* send time (coordinated-omission corrected). "Sustains" = 100% success and a valid run (load generator not starved). Full tables: [BENCHMARK_RESULTS](docs/BENCHMARK_RESULTS.md).

| | sustains | p50 / p99 @100 rps | p50 / p99 @200 rps | under overload |
|---|---|---|---|---|
| V0 (reconstructed, sync writes) | ~200 rps | 8.7 / 25.5 ms | 16.0 / 85.2 ms | HTTP 500s |
| V1 (Redis-buffered) | ~300 rps | 5.5 / 15.5 ms | 6.8 / 42.1 ms | HTTP 500s |
| V2 (`noop` backend) | ~200 rps | 9.8 / 35.2 ms | 13.5 / 169.3 ms | 429 / 503 / 504, ledger still reconciles |

**V2 is slower than V1, and I'm keeping it that way.** V1 is fast because it doesn't durably record anything on the request path. V2 does two Postgres transactions per request so that a crash can't lose a charge or a request. I spent the profiling effort where the evidence pointed:

| V2 version | p99 @100 rps | @200 rps | what changed (evidence) |
|---|---|---|---|
| first | 86.8 ms | collapsed | — |
| + one-round-trip txns | 54.8 ms | collapsed | stage metrics: reserve 4.9 ms + complete 6.1 ms ≈ 90% of server time |
| + no pool pre-ping, pure-ASGI middleware | 35.2 ms | **sustained** | py-spy: pre-ping ≈ 4% of worker CPU; `BaseHTTPMiddleware` on every stack |

Every V2 run cross-checks client successes = Postgres `COMPLETED` = Prometheus (aggregated across 4 workers) = ledger rows = analytics rows delivered through the stream. They matched in every run, including overloaded ones.

**Noisy neighbour** (simulated backend; realtime 15 rps steady, batch flooding at 140 rps, model slots are the bottleneck):

| protection | realtime goodput (of 15 rps) | realtime p99 | realtime errors | batch served |
|---|---|---|---|---|
| none (one FIFO queue) | 0.4 rps | — (invalid run) | 411 | 135.7 rps |
| + batch rate limit | 14.0 rps | 385 ms | 35 | 92.1 rps |
| + batch concurrency limit | 15.0 rps | 109 ms | 0 | 41.5 rps |
| + tiered scheduler (reserved slot, priority, DRR) | 15.0 rps | **67 ms** | 0 | 37.8 rps |

Isolation isn't free: batch throughput drops, because a reserved slot sits idle whenever realtime doesn't need it.

**Routing ablation: my adaptive router didn't beat the simple policy.** With the large model as the bottleneck, `always_small` delivered 59.8 rps of standard goodput at p99 96 ms with 0 errors. "Prefer the large model when feasible" ran right up against the 2 s deadline (p99 1.94 s, 114 errors). The large model's quality advantage is *assumed*, not measured (simulated backend), so I changed the default to `small_first`. The router's remaining job is failover (breaker open) and deadline fallback. The ablation also exposed a cold-start trap that rejected 100% of realtime requests for a model with no samples yet (fixed, regression-tested).

**Overload (500 rps offered, sandbox):** V1 returned 84 HTTP 500s; V2 returned 0, shed load with 504s, and its ledger still reconciled exactly.

## Bugs my tests caught in my own V2 code
1. **Deadlock.** `reserve()` locked the billing period and *then* inserted the request row; duplicate idempotency keys deadlocked against `complete()`. Fixed with one global lock order.
2. **DRR starvation.** My first deficit round robin never rotated turns, so batch starved 40:0.
3. **Cancellation leak (1 in 25 runs).** Starlette's middleware runs handlers in an anyio cancel scope, which is level-triggered, so my "catch `CancelledError`, then write CANCELLED" never ran. Terminal writes now run in detached, drained tasks (0 in 40 after the fix).
4. **Redis pool** raised `MaxConnectionsError` under bursts instead of waiting.
5. **One HTTP 500 in a benchmark** turned out to be `sqlalchemy.exc.TimeoutError` missing from my handled-errors set.
6. **Too many round trips.** Above.
7. **Cold-start trap** in the router/scheduler interaction (above).

Details and the full limitation → fix → evidence table: [ENGINEERING_EVOLUTION](docs/ENGINEERING_EVOLUTION.md). Failure scenarios and their tests: [FAILURE_VALIDATION](docs/FAILURE_VALIDATION.md).

## Round 2: closing the gaps

| What | How it works | Evidence |
|---|---|---|
| **Separate model servers** | `python -m app.model_server --model small` loads the model once and owns the per-model scheduler (realtime reservation, DRR, deadlines). API workers are stateless; cancellation is propagated with `POST /cancel` | 5 integration tests: loaded once, cancel stops generation, realtime still served under a batch flood |
| **Real-model path** | `BACKEND_MODE=real` bills from actual input/generated token IDs (special tokens counted, early EOS billed as generated) | 12 tests with a tiny HF Llama, also run against real Qwen 0.5B on the M3; caught my own BOS assumption |
| **Token-level preemption** | `PriorityGate`: one generation on the GPU at a time; lower tiers hand over at the next decode step. `PREEMPT_POLICY=none` is the ablation | M3: realtime 67.9 % → 87.5 % (3 min), 94.6 % over 30 min; unit + real-HF tests for both policies |
| **Tracing** | OpenTelemetry spans for every stage; `traceparent` flows to the model server and, through the outbox, to the persistence worker; tail sampling keeps all errors and slow traces | `test_tracing.py`; `request_events.trace_id` links rows to traces |
| **Router hysteresis + CompilerBench priors** | No flapping at the deadline boundary (31 switches → 1). Cold-start estimates come from CompilerBench's `runs/llm/<id>/results.json`; mismatched hardware or backend is refused | unit tests against CompilerBench's exact schema |
| **DB at scale** | EXPLAIN ANALYZE at 100k / 1M / 10M rows. My first index (BRIN) made things *slower*; the b-tree took the SLO query from 514 → 4.9 ms at 10M (M3: 11.6 ms) | `results/db_scale/`, `results/db_scale/m3` |
| **Histogram accuracy** | V2 buckets estimate p95 within 10%; V1's buckets on the same data were off by +454% | `results/histogram_error/` |
| **Crash + DR drills** | SIGKILL an API worker mid-load: its in-flight requests become `EXPIRED`, charged $0, ledger reconciles. `pg_dump` → drop → restore: identical ledger hash, API serves on the restored DB. Redis flush and restart survived. Restore drill re-run on the M3: 11/11 | `results/crash_drill/`, `results/restore_drill/` |
| **Soaks** | Sandbox attempt 1 at 80 rps found 2 persistence-worker bugs: blocking reads timing out, and a failing step silently stopping the reconciler (its slow commits are still unexplained). Attempt 2: 143,538 requests, exact reconciliation. **M3, 3 hours: 863,015 requests, 100 % success, zero errors** | `results/soak_attempt1/`, `results/soak/`, M3_RESULTS §5 |
| **Investigation console** | `/console`: latency percentiles over time, queue/exec/overhead split, outcomes, freshness, request lookup with trace id, CSV export, run comparison | `test_analytics_console.py` |
| **AI performance investigator** | Typed read-only tools do all the math; findings are classed OBSERVED / POSSIBLE / CONFIRMED (only for single-variable comparisons) / INSUFFICIENT; logs are untrusted; optional LLM narration is rejected if it invents numbers | 9 real injected-fault runs + 3 derived scenarios. **First eval 9/11**; fixed two real flaws; **held-out set 11/11**. On the M3: 10/11, then 8/11 on a held-out set. It blamed Postgres for a slowdown that hit *every* stage, and blamed capacity when queueing was just a symptom of a slower model. I fixed the logic (specificity + causal order), not thresholds. **Fresh M3 held-out set: 10/10** (1 fault didn't manifest and isn't counted). Sandbox sets still 11/11 |
| **Quality eval** | 50 fixed items (QA, summarization, JSON, executed code, math), paired-bootstrap decision rule, human review sheet | M3: 1.5B beats 0.5B by +0.16 (CI +0.04 to +0.28) but is too slow for the standard deadline; human review not done yet |
| **Power / thermal** | powermetrics → Prometheus exporter, J/request and J/token, thermal verdict that must beat competing explanations | M3, 30 min: 3.5 J/request, 88 mJ/token, `no_degradation` |

## Run it

```bash
docker compose up -d postgres redis                    # or local PG16 + Redis 7
cp .env.example .env                                   # set API_KEY_PEPPER and ADMIN_API_KEY
make migrate && make api                               # API on :8000 (4 workers)
make worker                                            # persistence worker (separate process)

curl -X POST localhost:8000/admin/tenants -H "X-Admin-Key: $ADMIN_API_KEY" \
     -H 'content-type: application/json' -d '{"name":"acme","sla_tier":"realtime","monthly_budget_usd":"5"}'
curl -X POST localhost:8000/v2/inference -H "X-API-Key: <key shown once>" -H 'Idempotency-Key: o-1' \
     -H 'content-type: application/json' -d '{"prompt":"hello","max_tokens":32}'
```

Tests (needs PG + Redis and a `slaforge_test` database): `make test` → 195 tests, no mocks for Redis atomicity or Postgres transactions.

Benchmarks: `make bench-smoke`, or `benchmarks/experiments.sh A|R|B|C|D`. Each run writes an immutable `results/<run_id>/` with a manifest (commit, hardware fingerprint, deps, config, checksums). Compare runs with `make gate BASE=… CAND=…`.

On a Mac with passwordless `sudo powermetrics`, add `--power` to `run_bench.py` to integrate SoC power over the load window (J/request, J/SLA-compliant request, J/delivered token). Real-model runs: [RUN_ON_M3](docs/RUN_ON_M3.md).

## What's next
- Human review of the quality sheet, so the summarization scores mean something.
- A routing policy that sends **batch** to the 1.5B model (its deadline allows 4.5 s) and keeps realtime/standard on 0.5B, with an A/B.
- Make an in-progress prefill preemptible (chunked prefill); that's most of the remaining realtime gap (94.6 % vs 100 %).
- Pre-auth load shedding so tier priority survives total overload (V2's realtime goodput lost to V1 at 1,500 rps).
- Confirm the efficiency-core explanation with a clean intervention. `taskpolicy -b` throttled everything, the generator too, and was inconclusive.
- A long soak with real models, and a thermal run under heavy load. The 30-min run was only ~2 W, which says nothing about a fanless Air pushed hard.
