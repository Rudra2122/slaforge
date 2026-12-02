# Remaining limitations (honest list)

No distributed system is "fail-proof". This lists what V2 does **not** guarantee and what has **not** been measured.
Everything in the plan is now implemented and tested; the gaps below are about **evidence that needs hardware this
sandbox doesn't have**, plus a few design limits.

## Implemented, but measured only in the Linux sandbox (needs the M3 — see RUN_ON_M3.md)
| Item | What exists | What's missing |
|---|---|---|
| Real models (3, 16, 17) | `RealBackend` + separate model server, exercised end-to-end with a **real trained BPE tokenizer and a tiny random-weight Llama** (billing from actual token IDs, early EOS, cancellation, context limits) | Latency/throughput of real Qwen 0.5B/1.5B. Hugging Face downloads are blocked in the sandbox. |
| Quality eval (18) | 50-item suite, deterministic scorers, paired-bootstrap decision rule, human review sheet; pipeline run against real-mode model servers | Real scores. The tiny fixture scores 0 by design. No human review done yet. |
| Power (35) | powermetrics collector, energy integrator, Prometheus exporter, `--power` in the harness | Any real power sample. Parsed only against **synthetic** plists. |
| Thermal (36) | windowed analysis with competing-explanation checks; plugged into the investigator | Real thermal data. Tested on **synthetic** series. |
| CompilerBench priors (37) | reads CompilerBench's real `results.json` schema, refuses other hardware/backends | A real CompilerBench LLM run on the M3 (tested on a schema-exact **synthetic** fixture). |
| Soak (33) | Two 30-min soaks on the separated architecture. Attempt 1 found 2 bugs plus an unexplained commit slowdown; attempt 2 (fixed) was valid and stable | A 2–4 h soak, any soak with real models, and the cause of attempt 1's slow commits (not instrumented then; it is now). |
| V0 baseline (1) | `v0-reconstructed` tag | The original V0 isn't in any history; the reconstruction can't recover the historical 44 req/s run. |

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
- **Durability costs capacity:** on the 2-vCPU sandbox V2 sustains ~200 rps vs V1's ~300 rps (experiment A).
- **Tracing** exporters: `console`, `memory`, `otlp`. Only `memory` (tests) and `none` were exercised.

## Fault-injection knobs
`FAULT_REDIS_DELAY_MS` and `FAULT_DB_DELAY_MS` exist only to evaluate the investigator. They default to 0, and they show up in run config diffs if set.
