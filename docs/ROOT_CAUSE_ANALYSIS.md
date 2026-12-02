# Root-cause analysis: the 489 failures in V1's benchmark CSV

`results/load_test_failures.csv` (original M3 run): **482 × HTTP 500**, **7 × ConnectionResetError(54)**, out of 66,398 requests (0.736%).
The original run kept no server logs, so the CSV alone cannot identify a cause.

## Method
Re-ran V1 (`v1-baseline` tag, unmodified app code) on a Linux sandbox — 2 vCPU, Postgres 16 with default `max_connections=100`, Redis 7 — under the original Locust user mix, capturing server logs and sampling `pg_stat_activity` every 2 s. Evidence: `results/v1_failure_repro/`.

| Run | Users | Requests | HTTP 500 | Resets / disconnects |
|---|---|---|---|---|
| A | 300 | 19,321 | 0 | 4 RemoteDisconnected |
| B | 900 | 20,954 | 5,507 | 199 ConnectionReset + 33 RemoteDisconnected |

## Finding 1 — HTTP 500s: Postgres connection exhaustion (confirmed on sandbox)
Every server-side exception in run B is the same class (`run_b_server_error_classes.txt`):
`psycopg2.OperationalError: FATAL: sorry, too many clients already`.

Mechanism, from the code:
1. `app/database.py`: `pool_size=20, max_overflow=40` **per process** → 4 Gunicorn workers may open **240** connections; Postgres allows **100**.
2. `app/api/auth.py`: the Redis "cache hit" path still runs `db.query(Tenant)`. Every request checks out a connection. The README's "the hot path touches PostgreSQL zero times" was false.
3. The query is synchronous inside an `async def`, so it blocks the event loop while holding the connection, which raises per-worker concurrency on the pool.

**For the original M3 run this is a strong candidate, not a confirmed cause:** same code, same default limit, but no server logs exist from that run.

## Finding 2 — resets: keep-alive race (reproduced, not proven unique)
Uvicorn's default keep-alive timeout is 5 s; Locust `BatchTenant` waits `between(2, 5)` s between requests. The server can close an idle connection at the moment the client reuses it, which shows up client-side as `RemoteDisconnected` / `ConnectionResetError`. Reproduced at a low rate in run A (no overload). At 900 users, resets also come from overload, so this is one cause, not necessarily the only one.

## Finding 3 — boot race (found while setting up)
On an empty database, all 4 workers run `Base.metadata.create_all()` at import time and race on `CREATE TYPE slatier` → `UniqueViolation` → workers exit → "Worker failed to boot". It only works on a database where the schema already exists.

## Fixes and verification
| Cause | Fix | Verification |
|---|---|---|
| Pool > max_connections | Bounded async pool (`DB_POOL_SIZE=5`, overflow 0), startup check that `(workers+1)·pool + reserve ≤ max_connections` | V2 overload run D: zero 500s (docs/BENCHMARK_RESULTS.md) |
| DB query on auth cache hit | Versioned principal cached by key digest; hit = 0 queries | `test_auth_cache_hit_does_zero_db_queries` |
| Sync DB in async handlers | asyncpg + async SQLAlchemy; event-loop lag histogram | `slaforge_event_loop_lag_seconds` |
| Keep-alive race | `keepalive = 75` s in gunicorn.conf.py (> any client idle) | V2 runs show 0 connection errors (see results) |
| Import-time DDL race | Alembic only; startup verifies schema version | app refuses to start on wrong schema |
| Unexplained 500s in general | Global exception handler logs class + path; dependency errors counted by type | `slaforge_dependency_errors_total` |

## Other V1 discrepancies found
- README reports 558 req/s / 67,066 requests; the CSV in the same repo says 553.18 req/s / 66,398. No artifact ties either number to a commit. V2 runs write immutable manifests with commit, hardware, config and checksums.
- `.gitignore` was a pasted shell heredoc (`cat > .gitignore << 'EOF'` …) and ignored `results/` and `*.csv`, so benchmark evidence wasn't versioned.
- The initial Alembic migration's `downgrade()` left the `slatier` enum type behind, so `upgrade` after `downgrade` failed.

## Finding 4 — realtime misses on real models: one accelerator, run-to-completion (found on the M3)

**Symptom.** Qwen2.5-0.5B on an M3 (MPS), mixed realtime (16 tok, 400 ms deadline) + standard (64 tok, 2 s) at 0.3 rps each: realtime success **71 %**, standard 98 %. Reserving a realtime slot (`SMALL_SLOTS=2, REALTIME_RESERVED_SLOTS=1`) changed nothing: identical counts.

**Isolation (one variable at a time, same seed → same requests).**

| run | realtime success |
|---|---|
| mixed, 1 slot | 71 % |
| mixed, 2 slots / 1 reserved | 71 % (identical counts) |
| mixed, prompts broken out | failures on 4 of 5 prompts → not the long prompt |
| realtime overlapped a running standard request | 10/15 failed (67 %) vs 6/41 (15 %) without overlap |
| realtime only | 93 % (p99 398 ms: 16 tokens is near the M3's floor) |
| mixed, realtime 8 tokens | 80 % — successes p99 329 ms; misses are bimodal (waiting), not slow decode |

**Root cause (code).** `RealBackend` ran generation on a single-thread executor. A reserved scheduler slot let the realtime request *start*, and then it queued behind the in-flight standard `generate()` (~900 ms) inside the executor. The scheduler's priority ended at the slot; the accelerator was FIFO and run-to-completion.

**Fix.** `PriorityGate` (app/workers/backends.py): one thread per slot; exclusive device access ordered by tier; after every decode step (HF `StoppingCriteria` hook) a lower-tier holder hands the device to a waiting higher-tier request. Worst-case realtime wait ≈ one decode step + an in-progress prefill. Equal tiers never preempt each other. `PREEMPT_POLICY=none` keeps the old behaviour as the ablation baseline. Truly concurrent generation on one MPS device was rejected: two generations slow each other and multi-threaded MPS use is fragile.

**Verification.** `tests/unit/test_priority_gate.py` (handover at step boundary, baseline, no equal-tier thrash, mutual exclusion under 6-thread contention); `tests/integration/test_real_backend.py::test_realtime_preempts_running_standard_generation` with real HF `generate()` for both policies (10/10 repeats). M3 A/B, same seed and workload, only `PREEMPT_POLICY` differs (`results/20261202T164125Z_m3_real_preempt_none`, `results/20261202T164457Z_m3_real_preempt_token`):

| | none (old) | token (fix) |
|---|---|---|
| realtime success | 67.9 % | **87.5 %** |
| realtime timeouts | 18 | 7 |
| realtime p50 / p95 (successes) | 323 / 387 ms | 283 / 328 ms |
| standard success | 98.1 % | 96.2 % |
| standard p95 | 1,612 ms | 1,627 ms |
| SLA-compliant goodput, all | 0.5 rps | 0.6 rps |

Realtime alone on this hardware reaches 93 %, so the fix recovers ~20 of the ~25 points lost to contention. The rest: an in-progress standard *prefill* is not preemptible, and 16 tokens in 400 ms is near the M3's floor (realtime-only p99 398 ms). Standard paid one extra timeout and no p95 change. All reconciliation checks pass in both runs.

**Cost.** Standard requests that get preempted take longer by the realtime work that ran in between; that is the intended trade for a deadline-tiered system and is reported (`yields`, `gpu_wait_ms` per request; `/stats` → `gate`).
