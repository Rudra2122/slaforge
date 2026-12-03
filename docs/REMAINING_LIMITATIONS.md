# Remaining limitations (honest list)

No distributed system is "fail-proof". This lists what V2 does **not** guarantee and what has **not** been measured.
Everything in the plan is implemented and tested, and the hardware items have now been measured on my M3. The gaps below are what those runs did *not* show, plus design limits.

## Evidence status after the M3 runs (see M3_RESULTS.md)
| Item | Measured | Still missing |
|---|---|---|
| Real models (3, 16, 17) | Qwen 0.5B/1.5B on the M3: latency, token-ID billing, the preemption A/B, 30-min sustained run | Throughput at higher rates (only ~0.6 rps tested; one fanless laptop GPU) |
| Quality eval (18) | 50 items, 0.5B vs 1.5B: +0.16 (CI +0.04 to +0.28) | Human review. 10 items per family. Summarization ROUGE-L doesn't discriminate at this answer length |
| Power (35) | 30 min: 3.5 J/compliant request, 88 mJ/token, 98 % sample coverage | Wall power; per-tenant attribution (by design not attempted); the early-vs-late power drop is unexplained |
| Thermal (36) | 30 min at ~2 W: `no_degradation` | Heavy sustained load on the fanless Air |
| Realtime on a shared GPU | Token-level handover: realtime 94.6 % over 30 min vs 92.9 % running alone | An in-progress prefill can't be preempted; 16 tokens in 400 ms is near the M3's floor |
| CompilerBench priors (37) | — | A real CompilerBench LLM run on the M3 (tested on a schema-exact synthetic fixture) |
| Soak (33) | Sandbox 30 min ×2; **M3 3 h, 863,015 requests, 0 errors** (simulated models) | A soak with real models; the cause of sandbox soak attempt 1's slow commits |
| V0 baseline (1) | `v0-reconstructed` tag | The original V0 isn't in any history; the reconstruction can't recover the historical 44 req/s run |

## Guarantees with stated limits
- **Revocation:** immediate, including under the stale-write-back race (versioned cache, see CONSISTENCY_MODEL). The only remaining window: if Redis is unreachable *at the moment of rotation*, entries already cached can live up to `AUTH_CACHE_TTL_S` (30 s). `STRICT_REVOCATION=true` removes the cache entirely.
- **Analytics** is at-least-once with idempotent apply, not exactly-once. A Redis crash (`kill -9`) can lose ≈1 s of stream entries with `appendfsync everysec`. A graceful restart lost nothing in the drill, and outcomes are always in Postgres.
- **Postgres RPO** = time since the last `pg_dump` (no WAL archiving on this single node). Restore was drilled and verified (ledger hash identical), but only at a small size.
- **Admission state** lives in Redis and isn't durable; losing it refills every bucket (drilled).
- **Circuit breakers** are per process.
- **The investigator** was evaluated on 11 labelled scenarios. Eval v1 scored 9/11; the two failures were fixed and a **held-out** regenerated set scored 11/11. Its rules know the incident types it was designed for; an unseen failure mode will most likely come back POSSIBLE or INSUFFICIENT, not wrong-but-confident, but that's not proven. LLM narration is optional and was not run (no API key here); the number/over-claim validator is unit-tested.
- **Full reconciliation audit** is O(n): ≈5.7 s at 10M rows. Run it hourly; the per-window check (36 ms at 10M) is what runs often.
- **Hot billing row:** every request updates its tenant's single billing-period row (twice), so one tenant's write throughput is bounded by ~1/commit latency. Fine at the measured loads (lock waits ≈ 0 in soak 2); striped counters would be needed for very hot tenants.
- **Single node.** Not highly available.
- **Single accelerator per model server:** generations are serialised on the GPU by design (PriorityGate). That protects realtime but caps throughput at one generation at a time per model.
- **Durability costs capacity:** V2 saturates at ~200 rps vs V1 ~300 on the sandbox, ~800 vs ~1,000 on the M3.
- **Total overload (M3, 1,500 rps):** V2 returns no HTTP 500s, but ~11 % of requests fail at the connection level and realtime priority is lost, because it is enforced after auth/admission. Latencies above the knee are invalid on one machine (the generator shares the saturated CPU).
- **Investigator:** 10/10 on a fresh M3 held-out set after two rounds of fixes; 11 scenario types only. Unseen failure modes are most likely reported as POSSIBLE or INSUFFICIENT, but that isn't proven. Scenario magnitudes are hardware-dependent (two didn't manifest on the M3 at sandbox sizes).
- **Core-scheduling explanation** for latency falling with load is a correlation over four loads; one intervention attempt (`taskpolicy -b`) was too blunt to be conclusive.
- **Tracing** exporters: `console`, `memory`, `otlp`. Only `memory` (tests) and `none` were exercised.

## Fault-injection knobs
`FAULT_REDIS_DELAY_MS` and `FAULT_DB_DELAY_MS` exist only to evaluate the investigator. They default to 0, and they show up in run config diffs if set.
