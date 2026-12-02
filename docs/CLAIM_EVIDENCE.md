# Claim → evidence map

Rule: if a claim isn't in the right-hand column with an artifact, it doesn't go on the resume.

## Retire these V1 claims
| Old claim | Why it can't be defended |
|---|---|
| "558 req/s" | README says 558 / 67,066 req; the CSV in the same repo says 553.18 / 66,398. No artifact ties either to a commit. 489 requests failed in that run. |
| "12× throughput (44 → 558)" | The 44 req/s run has no artifact and the V0 code isn't in any history. The reconstructed V0 sustained ~200 rps on the sandbox; you can't attribute 12× to one change. |
| "Zero SLA breaches" | Breach = hardcoded mock latency (5/15 ms) vs budget, so it was zero by construction. |
| "Hot path touches PostgreSQL zero times" | The auth cache hit still queried Postgres; that's what caused the 500s. |
| "batch can never starve realtime" | V1 had no queue, no concurrency limit, and the rate limiter was commented out. |

## Claims V2 can defend (sandbox numbers; re-measure on the M3 before quoting)
| Claim | Evidence |
|---|---|
| Reproduced and root-caused V1's HTTP 500s: Postgres connection exhaustion (4 workers × 60-conn pools vs max_connections 100) triggered by an auth cache that still hit the DB | `results/v1_failure_repro/`, `docs/ROOT_CAUSE_ANALYSIS.md` |
| Replaced destructive Redis buffering with a transactional outbox + Redis Streams consumer group (at-least-once, idempotent), validated by crash-window tests | `tests/failure/test_event_persistence.py` |
| Atomic budget reservations with a DB-enforced invariant; 25 concurrent $0.10 requests against $1.00 admit exactly 10 | `test_concurrent_reservations_never_overspend` |
| Single Lua script for rate + token + concurrency admission using Redis server time; 1000 racing calls from 4 clients admit exactly the burst | `test_concurrent_four_workers_no_excess_admission` |
| Every V2 benchmark run reconciles client successes = Postgres = Prometheus (aggregated across 4 workers) = ledger = stream-delivered analytics | `results/experiments/*/reconciliation.json` |
| Profile-driven optimisation: stage telemetry + py-spy → single-round-trip transactions, no pre-ping, pure-ASGI middleware; V2 p99 at 100 rps 86.8 → 35.2 ms and sustainable load ~150 → ~200 rps | `results/experiments_pre_opt`, `_opt1`, `experiments`; `docs/BENCHMARK_RESULTS.md` |
| The durability has a measured cost: on the same 2-vCPU box V1 sustains ~300 rps and V2 ~200 rps | `docs/BENCHMARK_RESULTS.md` (experiment A) |
| 130 tests against real Postgres + Redis; tests and experiments found 7 bugs in my own V2 code (deadlock, DRR starvation, cancellation leak, cold-start trap, …) | `docs/ENGINEERING_EVOLUTION.md` |
| Under a 140 rps batch flood, layered admission + a tiered scheduler raised a 15 rps realtime tenant's deadline-meeting goodput from 0.4 to 15 rps (p99 67 ms, 0 errors), at a measured cost in batch throughput | experiment B (simulated backend) |
| Ran a routing ablation; my adaptive router showed no advantage over a static policy, so I made the simpler policy the default and kept adaptive routing for failover | experiment C |
| Under overload V1 returned HTTP 500s; V2 returned none and its ledger still reconciled | experiment D |

| Built an evidence-grounded performance investigator; scored 11/11 on a held-out set of real injected incidents after a first evaluation (9/11) exposed two flaws I fixed | `results/investigator_eval*`, `analytics_agent/` |
| Validated crash recovery with real SIGKILLs and a backup/restore drill (identical ledger hash after restore) | `results/crash_drill/`, `results/restore_drill/` |
| Measured query plans at 10M rows; a b-tree index took the SLO query from 514 ms to 4.9 ms, after a BRIN attempt measurably made it worse | `results/db_scale/` |

## Not claimable yet
Real-model (Qwen) latency, model quality scores, power/energy per request, thermal behaviour, multi-hour soak, HA. Run RUN_ON_M3.md first.
