# Engineering evolution

Status key: ✅ implemented **and** evidence exists in this repo · 🟡 implemented, evidence partial · ❌ not done.
Rule I hold myself to: nothing moves to ✅ without a test or a result artifact I can point to.

| # | Initial limitation (V1) | What I did | Evidence | Status |
|---|---|---|---|---|
| 1 | Synchronous DB writes (V0, ~44 rps per README) | V1 Redis buffering → V2 durable outbox + idempotent consumer | V0 is a **reconstruction** (`v0-reconstructed` tag); experiment A | 🟡 V0 not original code |
| 2 | Destructive `RPOP` before commit | Outbox → Redis Streams consumer group, XACK after commit, XAUTOCLAIM, dead-letter | `tests/failure/test_event_persistence.py` (7 tests) | ✅ |
| 3 | Cost `GETDEL` before commit, `except: pass` | Postgres ledger, unified completion txn | `test_concurrent_budget.py`, reconciliation in every run | ✅ |
| 4 | Stale budget check, no reservation | Atomic conditional reservation + DB CHECK invariant | `test_concurrent_reservations_never_overspend` (25 × $0.10 vs $1 → exactly 10) | ✅ |
| 5 | Rate limiter commented out | Enabled, fail-closed | `test_rate_limit_enforced_end_to_end`, `test_redis_outage_fails_closed` | ✅ |
| 6 | "Token bucket" was a sliding-window log counting rejections | One Lua script: refill, rate + token-workload + concurrency, all-or-nothing, Redis TIME | 12 tests in `test_atomic_admission.py` incl. 1000 racing calls from 4 clients | ✅ |
| 7 | No queue (router read empty Redis lists) | Per-model bounded scheduler: reserved realtime slots, strict priority, DRR | `test_scheduler.py` (11), experiment B | ✅ |
| 8 | Tenant starvation | Rate + tokens + per-tenant + global concurrency + reserved slots + DRR | experiment B: realtime goodput 0.4 → 15.0 of 15 rps under a 140 rps batch flood; p99 67 ms | ✅ (simulated backend) |
| 9 | Escalated to the slower model; "forced_large_no_good_option" | Feasibility router; rejects when nothing fits. Experiment C: **no advantage over always_small** on measured metrics, so the default is now `small_first` (large = fallback) | `test_router_*`, experiment C | ✅ mechanism; ❌ quality |
| 10 | p95 from last 100 untimestamped samples, sorted per request | Time-windowed, segmented, cached estimates; prediction-error histogram | `test_estimator_cold_start_window_and_cache` | 🟡 no hysteresis |
| 11 | Hardcoded 5/15 ms latency | Backends never report latency; caller measures | `test_success_path_is_measured_charged_and_reconciled` | ✅ |
| 12 | SLA = mock latency vs p95 | SLI/SLO/deadline separated; breach table; offline SLO eval | `docs/SLA_CONTRACTS.md`, `test_every_tier_has_its_contract` | ✅ |
| 13 | `len(prompt.split())` tokens, `max_tokens` as output | Tokenizer interface; REAL uses model token IDs | SimTokenizer tested; **REAL not run** | 🟡 |
| 14 | Unvalidated quality assumption | — | — | ❌ |
| 15 | Unauthenticated tenant endpoints; key in responses | Admin vs tenant scopes; key shown once | 12 security tests | ✅ |
| 16 | Plaintext API keys | HMAC-SHA256 digests, rotation, revocation, expiry | `test_plaintext_key_never_stored_in_postgres_or_redis` | ✅ |
| 17 | Auth cache hit still queried Postgres | Versioned principal keyed by digest; explicit invalidation | `test_auth_cache_hit_does_zero_db_queries` | ✅ |
| 18 | Sync DB in async handlers; 4×(20+40) pool vs 100 | asyncpg, bounded pool, startup budget check | ROOT_CAUSE_ANALYSIS.md, experiment D | ✅ |
| 19 | Unbounded model execution | Bounded slots per model per process | scheduler tests | 🟡 not separate processes |
| 20 | No circuit breakers | Per-process breaker, half-open probes, router-aware | `test_breaker_*` | ✅ |
| 21 | `/health` always OK | live / ready / startup; ready checks PG, Redis, breakers, draining | `test_readiness_reports_dependency_failure` | ✅ |
| 22 | No shutdown lifecycle | Lifespan: drain, cancel queued, settle, drain background writes | `test_graceful_shutdown_cancels_queued_and_settles` | ✅ |
| 23 | `created_at` = flush time | Six lifecycle timestamps + monotonic durations | schema `0002_v2` | ✅ |
| 24 | Per-worker Prometheus registries | Multiprocess mode, livesum/livemax gauges | every V2 run: Prometheus = DB = client | ✅ |
| 25 | Buckets started at 50 ms | 1 ms – 5 s incl. SLA edges | METRIC_CATALOG.md | 🟡 error vs raw not measured |
| 26 | tenant_id + free-text labels | Closed enums | `test_metrics_labels_are_bounded` | ✅ |
| 27 | No tracing | Stage timestamps + structured logs | — | ❌ OTel |
| 28 | 489 unexplained failures | Reproduced; 500s = PG `too many clients` | `results/v1_failure_repro/` | ✅ sandbox / 🟡 M3 |
| 29 | Aggregate-only, closed-loop, 120 s, README≠CSV | Open loop, per-tier, CO-corrected, manifests, generated tables | `benchmarks/`, `results/experiments/` | ✅ / ❌ soak |
| 30 | CI gate defaulted missing p95 to 0 | Strict gate | 11 gate tests | ✅ |
| 31 | No tests (4 empty files) | 130 tests, real PG + Redis | `pytest tests` | ✅ |
| 32 | No power/thermal data | powermetrics collector + integrator | synthetic-fixture tests only | 🟡 not run on M3 |
| 33 | No AI investigator | — | — | ❌ |

## Bugs the new tests found in my own V2 code
These are the most useful interview material, because each one is a "the first version was wrong" story with a test that proves the fix.

1. **DRR starvation.** My first deficit-round-robin re-credited the current queue instead of rotating turns. Batch starved 40:0 under standard load. Caught by `test_drr_weights_standard_over_batch`.
2. **Deadlock.** `reserve()` locked the billing-period row and *then* inserted `request_events`. A concurrent request with the same idempotency key waited on the unique index while holding the period lock, and `complete()` held the event row while waiting on the period. Postgres killed one with `deadlock detected`, which surfaced as 503s. Fix: one global lock order, `request_events → reservations → periods`. Caught by `test_concurrent_same_idempotency_key_single_charge`.
3. **Redis pool exhaustion.** redis-py's default async pool raises `MaxConnectionsError` instantly instead of waiting. Switched to `BlockingConnectionPool`. Caught by the 1000-call admission race test.
4. **Cancellation leak (1 in 25 runs).** Starlette's HTTP middleware runs handlers in an anyio cancel scope, and anyio cancellation is level-triggered. After a client disconnect every later `await` is cancelled again, so "catch CancelledError then write CANCELLED" silently didn't write. Requests stayed `ADMITTED` until the reconciler swept them. Fix: terminal writes run in tracked detached tasks, drained on shutdown. 0/40 after the fix, with cancellation at 10 lifecycle points.
5. **Pool timeout → HTTP 500.** `sqlalchemy.exc.TimeoutError` wasn't in my handled set. Found as exactly one 500 in experiment A at 300 rps. Now 503, with a regression test.
6. **Too many round trips.** Stage telemetry showed `reserve` + `complete` ≈ 11 ms of ~12 ms server time. Collapsed each into a single CTE statement. Then CPU attribution (V2 API workers ≈ 4.6× V1's CPU) + py-spy pointed at pool pre-ping and `BaseHTTPMiddleware`. p99 @100 rps went 86.8 → 54.8 → 35.2 ms, and 200 rps went from collapsing to sustained.
7. **Cold-start trap.** In the routing ablation, `always_large` rejected 100% of realtime requests: the conservative cold estimate (400 ms) equalled the deadline, so nothing ever ran, so the estimate never warmed. Cold estimates now drive routing only. Regression test: `test_cold_start_does_not_trap_a_model`.
8. **My own experiment design was wrong once.** The first noisy-neighbour run offered 270 rps, saturated the 2-vCPU machine and starved the load generator, so it measured the box, not isolation. I redesigned it so model slots are the bottleneck; the bad run is kept in `results/experiments_confounded/`.
