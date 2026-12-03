# Results on my MacBook Air M3 (real Qwen models)

Everything here was run on my own laptop on 2026-12-02: MacBook Air M3 (Mac15,12, 8 CPU cores, fanless), macOS 26, plugged in, other apps closed. Models: Qwen2.5-0.5B-Instruct ("small") and Qwen2.5-1.5B-Instruct ("large") via Hugging Face transformers on the Apple GPU (MPS, fp16). Each run folder under `results/` has its manifest (commit, hardware fingerprint `112c89c2c5baeda8`, deps, config, workload hash).

Latencies are client-side, measured from the *intended* send time (coordinated-omission corrected). "Success" means HTTP 200 within the tier deadline (realtime 400 ms, standard 2 s). Every run below passed all seven reconciliation checks (client = Postgres = Prometheus = ledger = analytics, no stuck requests, ledger audit OK), including the ones with lots of timeouts.

## 1. What real models can actually do here

| run | workload | result |
|---|---|---|
| `20261202T155954Z_m3_real_qwen` | the sandbox mix (realtime 64 tok, standard 128 tok), 3 rps | **1.5 % success.** The mix I'd tuned on the simulated backend is ~5× over capacity and the realtime deadline is infeasible. |
| `20261202T160621Z_m3_real_qwen_low` | standard only, 128 tok, 0.2 rps (no queueing) | 67 % success; successes p50 1.7 s; the other third hit the 2 s deadline. All on the 0.5B model. 128 tokens ≈ 1.7–2.1 s ≈ 75 tok/s. |

So I added `--max-tokens tier=N` to the harness (recorded in the manifest and workload hash) instead of loosening the SLA deadlines. Realtime 16 tokens and standard 64 tokens is the sized workload used for everything below.

## 2. The reserved realtime slot didn't work on real hardware, and why

Same seed, so the same requests, in every run; 0.3 rps realtime + 0.3 rps standard, 3 min.

| run | change | realtime success | notes |
|---|---|---|---|
| `…161225Z_m3_real_sized` | 1 slot | 71.4 % | realtime successes p50 278 ms; standard 98.1 % |
| `…161638Z_m3_real_sized_reserved` | 2 slots, 1 reserved for realtime | 71.4 % | **identical counts.** The reservation did nothing. |
| (prompt breakdown) | | | failures on 4 of 5 prompts, so it's not the long prompt |
| (overlap analysis) | | | realtime that overlapped a running standard request: 10/15 failed (67 %); no overlap: 6/41 (15 %) |
| `…162552Z_m3_real_rt_only` | realtime only | 92.9 % | p99 398 ms: 16 tokens is near this GPU's floor |
| `…163002Z_m3_real_rt8_mixed` | realtime 8 tokens | 80.4 % | successes p99 329 ms, still 11 timeouts → the misses are *waiting*, not slow decoding |

Root cause: `RealBackend` ran every generation on one executor thread. The reserved slot let a realtime request *start*, and then it queued behind the whole in-flight standard generation (~900 ms). Fix: one thread per slot plus a `PriorityGate` that gives the GPU to one generation at a time and makes a lower tier hand over at the next decode step when a higher tier is waiting. → [ROOT_CAUSE_ANALYSIS](ROOT_CAUSE_ANALYSIS.md) Finding 4.

| `PREEMPT_POLICY` | realtime success | realtime p50 / p95 | standard success | standard p95 | SLA goodput |
|---|---|---|---|---|---|
| `none` (old) — `…164125Z` | 67.9 % | 323 / 387 ms | 98.1 % | 1,612 ms | 0.5 rps |
| `token` (fix) — `…164457Z` | **87.5 %** | 283 / 328 ms | 96.2 % | 1,627 ms | 0.6 rps |

## 3. 30 minutes sustained, with the fix (`20261202T171526Z_m3_sustained_30min`)

1,049 requests, same sized workload, `PREEMPT_POLICY=token`.

| | realtime | standard |
|---|---|---|
| success | **94.6 %** | 96.1 % |
| p50 / p95 / p99 | 279 / 347 / 381 ms | 944 / 1,679 / 1,896 ms |

Realtime over 30 min (94.6 %) matches realtime running *alone* (92.9 %): with the gate, sharing the GPU with standard traffic costs almost nothing. The 3-min A/B (56 realtime requests) undersold it. 45 timed out and 3 expired in the queue; all were recorded and charged correctly.

**Thermal:** `thermal_analysis.py` verdict `no_degradation`. Thermal pressure stayed "Nominal" throughout; p95 went *down* late in the run (1,503 → 1,296 ms). Throughput was 9.8 % lower late, which the analysis attributes to the Poisson arrivals (offered load changed), not throttling. Caveat: this is a light load (~1.9 W average), so it says nothing about a fanless Air under sustained heavy load.

**Energy** (powermetrics, SoC CPU+GPU+ANE, *not* wall power, not per tenant; 98 % sample coverage, max gap 0.53 s):

| | |
|---|---|
| total | 3,490 J over 30 min, 1.94 W average |
| per SLA-compliant request | 3.50 J |
| per delivered token | 88 mJ (39,584 tokens) |

These divide *all* SoC energy (including timed-out work and the ~30–50 mW idle floor) by useful output, so they're the cost per useful token, not the model's marginal energy. Power was 2.4 W early vs 1.7 W late; I think the early window includes model warm-up but I haven't verified that.

## 4. Is the 1.5B model worth it? (`results/quality/m3_qwen05_vs_15`)

50 fixed items, deterministic scorers, paired bootstrap over items.

| | 0.5B | 1.5B |
|---|---|---|
| overall | 0.52 | 0.68 |
| QA / summarization / JSON / code / math | 1.0 / 0.12 / 1.0 / 0.2 / 0.3 | 0.8 / 0.12 / 1.0 / 0.7 / 0.8 |
| latency p50 | 1.7 s | 4.5 s |
| cost (micro-USD for the suite) | 1,623 | 6,489 |

Large − small = **+0.16 (95 % CI +0.04 to +0.28)**, so the tool's rule says `prefer_large_justified`. I'm **not** switching to `quality_first`: the large model's 4.5 s median is over the standard deadline (2 s) and far over realtime's (400 ms), so it can't serve those tiers on this hardware. The gain is almost all code and math. Summarization scores 0.12 for both because ROUGE-L punishes 128-token answers against short references; that scorer doesn't discriminate here. 10 items per family is small; the QA gap is 2 items. No human review yet.

## 5. 3-hour soak (`20261202T174703Z_m3_soak_3h`, simulated backend)

Simulated models on purpose, so it's comparable to the sandbox soaks and stresses the gateway, ledger and persistence worker rather than the GPU.

| offered | completed | success | p50 / p95 / p99 / p99.9 | errors |
|---|---|---|---|---|
| 80 rps for 3 h | **863,015** | 100 % | 54 / 120 / 156 / 214 ms | 0 × 5xx, 0 connection, 0 rejected |

Load generator healthy throughout (dispatch lag p99 2.6 ms). All reconciliation checks passed at 863k requests.

## 6. The sandbox experiments, rerun on the M3 (`results/experiments_m3`, `results/step13_m3.log`)

Same scripts (`benchmarks/experiments.sh A R B C D`), same workloads, simulated/no-op models. 31 of 35 runs valid; the 4 invalid ones are explained below.

**A/E — capacity.** Experiment A (one generator process) never found a limit: every system handled everything up to 400 rps. The generator was the ceiling. I added a multi-process generator (`--gen-procs`) and split its "dispatch lag" into *generator loop lag* (the generator falling behind: run invalid) and *in-flight wait* (requests waiting for a connection slot because the server stopped answering: the server is **saturated**, and latency still counts the wait). Experiment E, 4 generator processes:

| | fine at | saturated at | how it fails |
|---|---|---|---|
| V1 (Redis-buffered) | 800 rps (p99 29 ms) | 1,000 rps | HTTP **500s** |
| V0 (reconstructed) | 600 rps (p99 568 ms at 800) | 1,000 rps | HTTP **500s** + connection errors |
| V2 | 600 rps (p99 9 ms) | 800 rps | **429** load shedding; 0 HTTP 500s at every load |

So the sandbox ranking holds, about 3× higher: V1 has the most headroom and V2 gives up ~25 % of it for durability. Below the knee, V2 costs ~2 ms p50 / ~4 ms p99 vs V1 at 100 rps (R, 5 repeats). Above the knee the whole Mac is CPU-bound, so the generator's own loop also lags (54–334 ms, vs 8–46 s of in-flight wait); those runs are marked invalid for latency, but the saturation point and the error classes are solid.

**D2 — overload at 1,500 rps** (6 generator processes): V1 returned **6,927 HTTP 500s** (the sandbox finding reproduces). V2 returned **0 HTTP 500s**: 4,123 × 429, 206 × 504 deadline expiry. Two honest caveats: ~4,900 V2 requests (11 %) failed at the **connection** level (ReadError/ConnectError), and V2's realtime goodput under total overload was *worse* than V1's (8.9 vs 88.9 rps). V2's tier priority only applies after auth and admission; when the HTTP/auth layer itself is CPU-bound, everything queues in front of it. Cheap pre-auth shedding would be the fix.

**F — why latency falls as load rises: the M3's core scheduling.** Same V2 run at four loads with CPU cluster telemetry (powermetrics):

| offered | p50 | p99 | SoC power | efficiency cores | performance cores |
|---|---|---|---|---|---|
| 50 rps | 12.1 ms | 20.8 | 0.38 W | 1,083 MHz, 15 % active | **70 MHz, 2 % active** |
| 100 | 7.0 | 18.3 | 0.73 W | 1,006 MHz, 17 % | 375 MHz, 4 % |
| 200 | 5.5 | 10.9 | 1.30 W | 1,183 MHz, 35 % | **2,379 MHz, 26 %** |
| 400 | 4.3 | 10.2 | 3.77 W | 1,390 MHz, 53 % | 2,605 MHz, 19 % |

At light load macOS runs everything on the efficiency cores; once the performance cores wake up (~200 rps) p50 drops by more than half. This is a correlation across four points. My one intervention attempt failed: `taskpolicy -b` at 400 rps (`…F_v2noop_power_rps400_ecore`) does much more than restrict to efficiency cores. Background QoS throttled everything, including the load generator, and p50 went to 286 *seconds*. That neither confirms nor refutes the explanation. (It did show the ledger reconciling exactly over 24,013 requests at 5-minute latencies.) A cleaner test would be the reverse: wake the performance cores at 50 rps with unrelated CPU load and see whether p50 drops.

**B — noisy neighbour: same conclusion, two runs invalid.**

| protection | realtime goodput (of 15 rps) | realtime p99 | batch served | valid |
|---|---|---|---|---|
| none (one FIFO queue) | 1.1 rps | >70 s | 114.8 rps | ❌ |
| + batch rate limit | 1.2 rps | >73 s | 103.6 rps | ❌ |
| + batch concurrency limit | 15.0 rps | 130 ms | 39.0 rps | ✅ |
| + tiered scheduler | 15.0 rps | **72 ms** | 32.1 rps | ✅ |

The first two collapsed so badly (60+ s latencies) that requests in flight exceeded the generator's 2,000-connection cap and it fell ~20 s behind; their latencies are lower bounds. The direction is unambiguous though, and differs from the sandbox in one place: on the sandbox the batch rate limit alone rescued realtime (14.0 rps); on the M3 it didn't (1.2). 90 rps of allowed batch plus 15 realtime is right at the slots' capacity, so a rate limit alone is fragile; the concurrency limit is what reliably protects realtime. Tiered scheduling then halves realtime p99 again (130 → 72 ms; sandbox: 109 → 67), at the cost of ~18 % batch throughput.

**C — routing: reproduced.** `small_first` = `always_small`: 59.8 rps standard goodput, p99 99 ms, 0 errors. `quality_first`: p99 1,949 ms against a 2 s deadline, 179 errors. `always_large`: collapses (19.8 of 59.8 rps, 1,588 errors).

**Investigator on the M3: three rounds, each fix tested on data it hadn't seen.**

| set | score | what it showed |
|---|---|---|
| M3 regeneration of the original scenarios | 10/11 | healthy repeat blamed on Postgres, but *every* stage slowed (`auth`, which never touches Postgres, +171 %; the sleep-only model stage +2 %). The host was running slower (see F). Gap: no **specificity** check |
| M3 held-out #1 (new seeds) | 8/11 | (a) model slowed 46 → 174 ms, queue wait rose 0.06 → 212 ms, and it blamed capacity because the queue delta was bigger: no **causal-order** rule; (b) the 75 rps batch overload didn't hurt an 8-core Mac, so "no regression" was right and the *grader* was wrong |
| **M3 held-out #2 (new seeds, both fixes, overload 400 rps)** | **10/10** | 1 scenario didn't manifest (losing 3 of 4 workers at 80 rps didn't slow an 8-core Mac) and is reported, not counted |

Fixes, all logic rather than thresholds: (1) blame a component only if its stages rose ≥ 2× more (relative) than stages that don't use it. Real faults clear that by 10–50×, the false positive was at 0.26×. (2) With unchanged load and workers, queue growth that comes with ≥ 50 % slower execution is attributed to execution. (3) The grader skips scenarios whose fault produced no user-visible change, using the raw load summaries, not the investigator. Both sandbox sets stay 11/11.

**DB at scale (ms, EXPLAIN ANALYZE):**

| query | 100k | 1M | 10M |
|---|---|---|---|
| SLO by tier, last hour | 0.04 | 0.39 | 11.6 |
| tenant usage this month | 0.01 | 0.04 | 1.6 |
| idempotency lookup | 0.003 | 0.004 | 0.02 |
| non-terminal requests | 0.02 | 0.31 | 51 |
| windowed recon (last hour) | 0.3 | 4.5 | 24 |
| full audit: terminal without outbox | 20 | 211 | 7,974 |

Slower than the sandbox at 10M (SLO query 4.9 → 11.6 ms, full audit ~5.7 → 8.0 s). Probably Homebrew's default Postgres memory settings, not verified. The 51 ms non-terminal query runs in the reconciler and is the one I'd look at next.

**Restore drill: 11/11 checks pass** (counts, ledger hash, period balances, invariants, schema, API ready and serving on the restored DB, Redis flush and restart). Backup 0.42 s / restore 0.35 s, but on a 590 KB database, so that's not an RTO claim.

## Bugs the M3 found that the sandbox couldn't

1. **Reserved realtime slot was a no-op on real models** (single generation thread). Fixed with `PriorityGate`; see §2.
2. **Benchmark crashed on a clean machine:** model servers inherited the API's Prometheus multiprocess dir, which didn't exist yet. My sandbox had a leftover dir from earlier runs.
3. **My tokenizer test assumed every tokenizer has a BOS token.** Qwen2 doesn't. The billing was right; the test was wrong.
4. **`j_per_generated_token` was always null** (hard-coded 0 tokens). Now filled from delivered tokens in Postgres.
5. **The load generator was the bottleneck,** and its validity check couldn't tell "generator behind" from "server saturated". Overloading also exposed a reconciliation check that compared authenticated requests against everything sent (one `503 auth_unavailable` failed it; no money involved).
6. **Investigator: no specificity check, no causal ordering, and a grader that scored unmanifested faults** (three rounds of held-out sets).
7. **Baseline setup:** V1/V0 needed two packages my sandbox happened to have, and the restore drill hard-coded a Linux `pg_dump` path.
8. **API-key revocation race:** a request that read Postgres just before a rotation committed could write the old key back into the cache, keeping it valid for up to 30 s. My docs had called that acceptable; the Mac's timing made the test fail every time. Fixed with a monotonic credential version checked atomically in Lua.
