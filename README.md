# SLAForge

A multi-tenant LLM inference gateway I built to learn what it actually takes to give tenants **latency deadlines** and **correct billing** at the same time: deadline-aware admission, a tier-aware scheduler, a feasibility router, and a Postgres ledger that doesn't lose or double-count money when things crash.

This is V2. V1 claimed more than it could prove, so I rebuilt it, tested it against real Postgres and Redis, then took it off my 2-vCPU sandbox and ran it on my own MacBook Air M3 with real Qwen models. The M3 broke several things I thought were done. This README covers what held up, what didn't, and what I changed. Every number comes from a run folder in `results/` with a manifest (commit, hardware fingerprint, config, checksums).

## At a glance

| | result | where |
|---|---|---|
| Ledger correctness | client = Postgres = Prometheus = ledger = analytics in **every** V2 run, including overload, crashes and a 3-hour soak (863,015 requests) | all `reconciliation.json` |
| Capacity (M3, no-op model) | V1 saturates at ~1,000 rps with **HTTP 500s**; V2 at ~800 rps with **429 load shedding, zero 500s** | M3_RESULTS §6 |
| Overload (M3, 1,500 rps) | V1: 6,927 × HTTP 500. V2: 0 × 500 (but 11 % connection errors, see limits) | M3_RESULTS §6 |
| Realtime on a shared GPU (real Qwen 0.5B) | reserved slot did nothing (71 % → 71 %); after my token-level preemption fix **67.9 % → 87.5 %**, and **94.6 %** over 30 min | M3_RESULTS §2–3 |
| Energy (M3, real model, 30 min) | **3.5 J per SLA-compliant request, 88 mJ per delivered token**, no thermal degradation | M3_RESULTS §3 |
| 0.5B vs 1.5B quality | 1.5B +0.16 (95 % CI +0.04 to +0.28), but 4.5 s median is too slow for the 2 s deadline | M3_RESULTS §4 |
| AI performance investigator | sandbox held-out 11/11; on the M3 it dropped to 8/11, I fixed two logic gaps, **fresh M3 held-out 10/10** | M3_RESULTS §6 |
| Tests | **195**, against real Postgres + Redis (no mocks for atomicity or transactions) | `make test` |

---

## Architecture (V2)

```
client ─► auth (digest-keyed, versioned cache, 0 DB queries on hit)
       ─► validation (tenant max_tokens, context = input + max_output ≤ limit, no silent truncation)
       ─► feasibility router  T̂ = queue + p95_exec(model, in/out bucket) × margin ≤ remaining deadline
       ─► Redis Lua admission  (rate bucket + token bucket + tenant & global concurrency lease, all-or-nothing)
       ─► Postgres reserve     (1 round trip: request row + conditional budget UPDATE + reservation)
       ─► model server         (one process per model; reserved realtime slots, strict priority,
                                DRR standard:batch = 3:1, bounded queues, expire-if-infeasible,
                                token-level GPU handover between tiers)
       ─► Postgres complete    (1 round trip, fenced by lease_token: terminal state + ledger + settle +
                                release + sla_breach + outbox)
persistence worker: outbox ─► Redis Stream ─► consumer group ─► analytics (idempotent); dead-letter;
                    reconciler expires abandoned reservations
```

Invariants (all tested): `settled + reserved ≤ budget` (a DB `CHECK`), a request is charged at most once (`UNIQUE` + fencing), every admitted request reaches exactly one terminal state, and a revoked API key stops working immediately. → [CONSISTENCY_MODEL](docs/CONSISTENCY_MODEL.md), [SLA_CONTRACTS](docs/SLA_CONTRACTS.md)

---

## Part 1: What V1 got wrong (and how I found out)

V1 reported **558 req/s, p95 28 ms, zero SLA breaches**. When I went back through it:

- **The 500s were connection exhaustion.** Every HTTP 500 was Postgres `too many clients already`: 4 workers × (pool 20 + overflow 40) = 240 connections against `max_connections=100`. The README said the hot path never touched Postgres, but the auth *cache hit* still ran a query. → [ROOT_CAUSE_ANALYSIS](docs/ROOT_CAUSE_ANALYSIS.md)
- **"Zero SLA breaches" was true by construction.** The mock models *returned* `latency_ms=5.0`, and that's what the SLA check compared against.
- **The rate limiter was commented out**, and it was a sliding-window log that counted rejected requests, not a token bucket.
- **Money could disappear.** The flusher removed usage from Redis *before* the Postgres commit, and cost updates ran inside `except: pass`.
- **Anyone could create tenants or read any tenant's API key** by id.
- **The four test files were empty**, and the CI gate turned a missing p95 into `0` and passed.
- Smaller ones: README and CSV disagreed (558 vs 553); the `.gitignore` was a pasted shell heredoc that ignored `results/`; workers raced on `CREATE TYPE` at boot.

V1 is preserved at tag `v1-baseline`. V0 (synchronous writes) isn't in any history, so `v0-reconstructed` is my reconstruction, labelled as such.

---

## Part 2: V2 on a 2-vCPU sandbox

Open-loop Poisson load (tier mix 20/50/30), latency measured client-side from the *intended* send time (coordinated-omission corrected). Full tables: [BENCHMARK_RESULTS](docs/BENCHMARK_RESULTS.md).

| | sustains | p50 / p99 @100 rps | p50 / p99 @200 rps | under overload |
|---|---|---|---|---|
| V0 (reconstructed, sync writes) | ~200 rps | 8.7 / 25.5 ms | 16.0 / 85.2 ms | HTTP 500s |
| V1 (Redis-buffered) | ~300 rps | 5.5 / 15.5 ms | 6.8 / 42.1 ms | HTTP 500s |
| V2 (`noop` backend) | ~200 rps | 9.8 / 35.2 ms | 13.5 / 169.3 ms | 429 / 503 / 504, ledger still reconciles |

**V2 is slower than V1, and I'm keeping it that way.** V1 is fast because it doesn't durably record anything on the request path. V2 does two Postgres transactions per request so a crash can't lose a charge. I spent profiling effort only where the evidence pointed:

| V2 version | p99 @100 rps | @200 rps | what changed (evidence) |
|---|---|---|---|
| first | 86.8 ms | collapsed | — |
| + one-round-trip transactions | 54.8 ms | collapsed | stage metrics: reserve + complete ≈ 90 % of server time |
| + no pool pre-ping, pure-ASGI middleware | 35.2 ms | **sustained** | py-spy: pre-ping ≈ 4 % of worker CPU; `BaseHTTPMiddleware` on every stack |

**Noisy neighbour** (realtime 15 rps steady, batch flooding at 140 rps, model slots are the bottleneck):

| protection | realtime goodput (of 15 rps) | realtime p99 | batch served |
|---|---|---|---|
| none (one FIFO queue) | 0.4 rps | — (invalid run) | 135.7 rps |
| + batch rate limit | 14.0 rps | 385 ms | 92.1 rps |
| + batch concurrency limit | 15.0 rps | 109 ms | 41.5 rps |
| + tiered scheduler (reserved slot, priority, DRR) | 15.0 rps | **67 ms** | 37.8 rps |

**Routing: my adaptive router didn't beat the simple policy.** "Prefer the large model when feasible" ran right up against the 2 s deadline (p99 1.94 s, 114 errors); `always_small` gave 59.8 rps goodput at p99 96 ms with 0 errors. So the default became `small_first`, and the router's job became failover and deadline fallback. The ablation also exposed a cold-start trap that rejected 100 % of realtime traffic for a model with no samples yet (fixed).

**Overload (500 rps, sandbox):** V1 returned 84 HTTP 500s; V2 returned 0 and its ledger still reconciled.

---

## Part 3: Taking it to real hardware (MacBook Air M3, real Qwen)

Everything below ran on my laptop (Mac15,12, 8 cores, fanless), plugged in, other apps closed. Models: Qwen2.5-0.5B ("small") and 1.5B ("large") on the Apple GPU (MPS, fp16). Full detail: [M3_RESULTS](docs/M3_RESULTS.md).

### 3.1 The first real-model run: 1.5 % success

The workload I'd tuned on the simulated backend asked Qwen 0.5B for 64 tokens in 400 ms. It does about 75 tokens/s on the M3, so that was never possible. I didn't loosen the deadlines; I added `--max-tokens tier=N` to the harness (recorded in the run manifest) and sized the workload to the hardware: realtime 16 tokens, standard 64.

### 3.2 The reserved realtime slot did nothing

Realtime success was **71 % with one slot and *exactly* 71 % with a slot reserved for realtime**. Same seed, same requests, identical counts. I ruled things out one at a time:

| test | result |
|---|---|
| is it the long prompt? | no: failures on 4 of 5 prompts |
| realtime alone | 93 % (16 tokens is near this GPU's floor) |
| realtime overlapping a running standard request | 67 % failed vs 15 % without overlap |
| 8 tokens instead of 16 | 80 %, and the misses were bimodal: waiting, not slow decoding |

**Root cause:** my real-model backend ran every generation on **one thread**. The reserved slot let a realtime request *start*, and then it queued behind the whole ~900 ms standard generation. The scheduler's priority stopped at the slot.

**Fix: `PriorityGate`.** One thread per slot; one generation on the GPU at a time; after every decoded token a lower tier hands the GPU to a waiting higher tier. I rejected running two generations truly in parallel on one MPS device: they slow each other down and multi-threaded MPS is fragile. `PREEMPT_POLICY=none` keeps the old behaviour for the A/B:

| same seed + workload | realtime success | realtime p95 | standard success | standard p95 |
|---|---|---|---|---|
| `none` (old) | 67.9 % | 387 ms | 98.1 % | 1,612 ms |
| `token` (fix) | **87.5 %** | 328 ms | 96.2 % | 1,627 ms |

Over **30 minutes** (1,049 requests): realtime **94.6 %** (p95 347 ms), standard 96.1 %. That matches realtime running *alone* (93 %), so sharing the GPU now costs almost nothing. The rest of the gap: an in-progress prefill can't be preempted, and 16 tokens in 400 ms is near the hardware floor.

### 3.3 Power and thermal (30 min, real model)

| | |
|---|---|
| total | 3,490 J, 1.94 W average (SoC CPU+GPU+ANE via powermetrics, **not** wall power) |
| per SLA-compliant request | **3.5 J** |
| per delivered token | **88 mJ** (39,584 tokens; includes energy spent on timed-out work) |
| thermal | pressure "Nominal" throughout; p95 *improved* late in the run; verdict `no_degradation` |

Caveat: ~2 W is a light load. This says nothing about a fanless Air pushed hard.

### 3.4 Is the 1.5B model worth it?

50-item eval (QA, summarization, JSON, executed code, math), paired bootstrap:

| | 0.5B | 1.5B |
|---|---|---|
| overall | 0.52 | 0.68 (+0.16, CI +0.04 to +0.28) |
| code / math | 0.2 / 0.3 | **0.7 / 0.8** |
| latency p50 | 1.7 s | **4.5 s** |
| cost | 1× | 4× |

The tool's rule said `prefer_large_justified`. I didn't switch: 4.5 s is over the 2 s standard deadline and far over realtime's 400 ms, so the quality win only matters where the deadline allows it (batch). Summarization scored 0.12 for both: ROUGE-L can't tell them apart at this answer length.

### 3.5 Rerunning the sandbox experiments on the M3

**My load generator became the bottleneck.** A single process topped out at ~400 rps, so the first capacity sweep found no limit at all, and the overload test was invalid. I made the generator multi-process (`--gen-procs N`, shards started together with a ready/go barrier, merged into one result) and split its "dispatch lag" into two numbers: **generator loop lag** (the generator falling behind → run invalid) and **in-flight wait** (requests waiting because the *server* stopped answering → the server is **saturated**, which is the result I'm looking for).

| | fine at | saturated at | how it fails |
|---|---|---|---|
| V1 | 800 rps (p99 29 ms) | 1,000 rps | HTTP **500s** |
| V0 | 600 rps | 1,000 rps | HTTP **500s** + connection errors |
| V2 | 600 rps (p99 9 ms) | 800 rps | **429** load shedding, 0 HTTP 500s |

Same ranking as the sandbox at ~3× the load. Below the knee, V2 costs ~2 ms p50 / ~4 ms p99 vs V1 (5 repeats each, p99 CV 0.05).

**Overload at 1,500 rps:** V1 returned **6,927 HTTP 500s**. V2 returned **zero** (4,123 × 429, 206 × 504). But it wasn't graceful everywhere: ~11 % of V2 requests failed at the connection level, and V2's realtime goodput was *worse* than V1's (8.9 vs 88.9 rps), because tier priority only applies *after* auth and admission, and those were CPU-bound.

**Noisy neighbour:** same conclusion, one difference. On the M3 the batch rate limit alone did *not* rescue realtime (1.2 of 15 rps; sandbox: 14.0). The allowed batch traffic sat right at slot capacity, so a rate limit alone is fragile; the concurrency limit is what reliably protects realtime. The tiered scheduler halved realtime p99 again (130 → 72 ms).

**Routing:** reproduced exactly. `small_first` 59.8 rps at p99 99 ms; `quality_first` p99 1.95 s with 179 errors.

**Why latency *falls* as load rises on the M3.** Every system got faster under more load (V2 p50 12.1 ms at 50 rps → 4.3 ms at 400). I added per-cluster CPU frequency to the power collector:

| offered | p50 | efficiency cores | performance cores |
|---|---|---|---|
| 50 rps | 12.1 ms | 1,083 MHz, 15 % busy | **70 MHz, 2 % busy** |
| 200 rps | 5.5 ms | 1,183 MHz, 35 % | **2,379 MHz, 26 %** |
| 400 rps | 4.3 ms | 1,390 MHz, 53 % | 2,605 MHz, 19 % |

At light load macOS keeps everything on the slow cores. That's a correlation over four points; my one intervention (`taskpolicy -b`) throttled everything, the load generator included, and was inconclusive.

**3-hour soak** (simulated models, 80 rps): **863,015 requests, 100 % success, zero errors, p99 156 ms**, exact reconciliation, `stable: true` (API and worker memory flat or falling; Postgres RSS rose ~122 MB/h, most likely cache warming, not confirmed).

**DB at 10M rows (M3):** SLO query 11.6 ms (sandbox 4.9), full audit 8.0 s (sandbox 5.7). The one I'd fix next: the reconciler's "non-terminal requests" query takes 51 ms at 10M rows, and it runs often. **Restore drill:** 11/11 checks pass (identical ledger hash, API serves on the restored DB).

### 3.6 The AI performance investigator

It's a rule-based tool: typed read-only tools do all the maths, and every finding is classed OBSERVED / POSSIBLE / CONFIRMED (only for single-variable comparisons) / INSUFFICIENT. Logs are treated as untrusted input. On the sandbox it went 9/11 → fixed two flaws → **11/11 held-out**. On the M3:

| set | score | what it exposed |
|---|---|---|
| M3 regeneration | 10/11 | blamed Postgres for a healthy run where *every* stage slowed (`auth`, which never touches Postgres, +171 %). The host was running slower (efficiency cores). No **specificity** check |
| M3 held-out #1 | 8/11 | model slowed 46 → 174 ms and queue wait rose 0.06 → 212 ms; it blamed capacity because the queue number was bigger. No **causal-order** rule. And the overload scenario didn't hurt an 8-core Mac, so the *grader* was wrong |
| **M3 held-out #2 (fresh seeds)** | **10/10** | 1 scenario didn't manifest (losing 3 of 4 workers at 80 rps didn't slow the M3) and is reported, not counted |

I fixed logic, not thresholds: blame a component only if its stages slowed ≥ 2× more than stages that don't use it (real faults clear that by 10–50×; the false positive was at 0.26×), and treat queue growth at unchanged load as a symptom of slower execution. Each fix was tested on a set it hadn't seen.

---

## Problems I hit, and what I did about them

**In my own V2 code (caught by tests on the sandbox)**
1. **Deadlock:** `reserve()` and `complete()` took locks in different orders. Fixed with one global lock order.
2. **DRR starvation:** my deficit round robin never rotated turns, so batch starved 40:0.
3. **Cancellation leak (1 in 25 runs):** Starlette's anyio cancel scope is level-triggered, so "catch `CancelledError`, then write CANCELLED" never ran. Terminal writes now run in detached, drained tasks (0 in 40).
4. **Redis pool** raised `MaxConnectionsError` under bursts instead of waiting.
5. **One stray HTTP 500:** `sqlalchemy.exc.TimeoutError` was missing from my handled-errors set.
6. **Too many round trips** per request (see Part 2).
7. **Router cold-start trap** rejecting 100 % of realtime for a model with no samples.
8. **Soak attempt 1** found two persistence-worker bugs: blocking reads timing out, and a failing step silently stopping the reconciler.

**Found only on the M3**
9. **API-key revocation race.** A request that read Postgres just before a key rotation could write the old key back into the cache, so a revoked key kept working for up to 30 s. My docs had called that acceptable; the Mac's timing made the test fail every time. Fixed with a monotonic credential version checked atomically in Lua.
10. **Reserved realtime slot was a no-op** with real models (single generation thread). Fixed with `PriorityGate` (3.2).
11. **Benchmark crashed on a clean machine:** model servers inherited the API's Prometheus directory before it existed. My sandbox had a leftover one.
12. **Benchmark gave up after 30 s** waiting for a real model to load, and hid the crash log. Now it waits up to 10 min and prints the log.
13. **My tokenizer test assumed every tokenizer has a BOS token.** Qwen2 doesn't. Billing was right; the test was wrong.
14. **Energy per token was always `null`** (hard-coded 0 tokens). Now filled from delivered tokens in Postgres.
15. **The load generator was the bottleneck**, and its validity check couldn't tell "generator behind" from "server saturated" (3.5).
16. **A reconciliation check was subtly wrong:** it compared *authenticated* requests against *everything* sent. One `503 auth_unavailable` under overload exposed it. No money involved.
17. **Investigator:** no specificity check, no causal ordering, and a grader that scored faults that never happened (3.6).
18. **The repo didn't install cleanly on a fresh Mac:** `requirements.txt` was missing `opentelemetry-sdk` and `psutil` (the very first `make test` failed on import), the V1/V0 baselines needed two packages my sandbox happened to have, and the restore drill used a Linux-only `pg_dump` path.
19. Small console bugs: an empty chart for a single data point, a negative "analytics lag", Compare defaulting to the same run twice.

**Claims I had to walk back**
- "Revocation worst case 30 s is acceptable": it wasn't (9).
- "V2 sustains ~200 rps vs V1 ~300": true for the sandbox; the M3 numbers are ~800 vs ~1,000.
- "V2 degrades gracefully under overload": no 500s, yes, but 11 % connection errors and lost realtime priority at 1,500 rps.
- "Investigator 11/11": true on sandbox data; it took two more rounds to hold on new hardware.
- "Prefer the large model when it's better": it *is* better, and still the wrong default here (3.4).

---

## Other pieces

| what | how it works | evidence |
|---|---|---|
| Separate model servers | one process per model owns its scheduler; API workers are stateless; cancellation propagates with `POST /cancel` | 5 integration tests |
| Real-model billing | billed from actual input/generated token IDs (special tokens counted, early EOS billed as generated) | 12 tests with a tiny HF Llama, re-run against real Qwen |
| Tracing | OpenTelemetry spans per stage; `traceparent` flows to the model server and through the outbox to the persistence worker; tail sampling keeps errors | `test_tracing.py` |
| Router hysteresis + CompilerBench priors | 31 → 1 route flips at the deadline boundary; cold-start estimates from CompilerBench results, refused on mismatched hardware | unit tests |
| Histogram accuracy | V2 buckets estimate p95 within 10 %; V1's were off by +454 % on the same data | `results/histogram_error/` |
| Crash drill | SIGKILL an API worker mid-load: in-flight requests become `EXPIRED`, charged $0, ledger reconciles | `results/crash_drill/` |
| Investigation console | `/console`: percentiles over time, queue/exec/overhead split, outcomes, data freshness, request lookup, CSV export, run comparison | `test_analytics_console.py` |

## Honest limits

- Single node, not highly available. Circuit breakers are per process.
- One generation at a time per model on the GPU, by design: it protects realtime but caps throughput.
- Total overload: V2's tier priority is lost once the auth/admission layer is CPU-bound.
- Beyond the knee, latencies on one machine are invalid (the generator shares the saturated CPU); knees and error classes are solid.
- The investigator knows 11 scenario types; unseen failure modes should come back POSSIBLE or INSUFFICIENT, but that isn't proven.
- No human review of the quality sheet yet. The core-scheduling explanation is a correlation, not an intervention.
- Sandbox soak attempt 1 had slow Postgres commits I never explained (not instrumented then; it is now).
- CompilerBench cold-start priors are tested only against a schema-exact synthetic file, not a real CompilerBench run on the M3.
- Full list: [REMAINING_LIMITATIONS](docs/REMAINING_LIMITATIONS.md).

## Run it

```bash
docker compose up -d postgres redis                    # or local PG16 + Redis 7
cp .env.example .env                                   # set API_KEY_PEPPER and ADMIN_API_KEY
make migrate && make api                               # API on :8000 (4 workers)
make worker                                            # persistence worker

curl -X POST localhost:8000/admin/tenants -H "X-Admin-Key: $ADMIN_API_KEY" \
     -H 'content-type: application/json' -d '{"name":"acme","sla_tier":"realtime","monthly_budget_usd":"5"}'
curl -X POST localhost:8000/v2/inference -H "X-API-Key: <key shown once>" -H 'Idempotency-Key: o-1' \
     -H 'content-type: application/json' -d '{"prompt":"hello","max_tokens":32}'
```

- Tests: `make test` → 195 tests (needs PG + Redis and a `slaforge_test` database).
- Benchmarks: `benchmarks/experiments.sh A|R|B|C|D|E|D2|F`; each run writes an immutable `results/<run_id>/`. Compare with `make gate BASE=… CAND=…`.
- Real models, power, thermal, quality on a Mac: [RUN_ON_M3](docs/RUN_ON_M3.md).

## What's next
- Pre-auth load shedding, so tier priority survives total overload.
- Chunked prefill, so an in-progress prefill can be preempted (most of the remaining realtime gap).
- Route **batch** to the 1.5B model (its deadline allows 4.5 s), with an A/B.
- Human review of the quality sheet.
- A clean intervention for the efficiency-core explanation, a real-model soak, and a heavy-load thermal run.

## Docs
[M3_RESULTS](docs/M3_RESULTS.md) · [ROOT_CAUSE_ANALYSIS](docs/ROOT_CAUSE_ANALYSIS.md) · [ENGINEERING_EVOLUTION](docs/ENGINEERING_EVOLUTION.md) · [FAILURE_VALIDATION](docs/FAILURE_VALIDATION.md) · [CONSISTENCY_MODEL](docs/CONSISTENCY_MODEL.md) · [SLA_CONTRACTS](docs/SLA_CONTRACTS.md) · [BENCHMARK_RESULTS](docs/BENCHMARK_RESULTS.md) · [METRIC_CATALOG](docs/METRIC_CATALOG.md) · [REMAINING_LIMITATIONS](docs/REMAINING_LIMITATIONS.md) · [RUN_ON_M3](docs/RUN_ON_M3.md)
