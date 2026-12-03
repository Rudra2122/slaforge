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

## Bugs the M3 found that the sandbox couldn't

1. **Reserved realtime slot was a no-op on real models** (single generation thread). Fixed with `PriorityGate`; see §2.
2. **Benchmark crashed on a clean machine:** model servers inherited the API's Prometheus multiprocess dir, which didn't exist yet. My sandbox had a leftover dir from earlier runs.
3. **My tokenizer test assumed every tokenizer has a BOS token.** Qwen2 doesn't. The billing was right; the test was wrong.
4. **`j_per_generated_token` was always null** (hard-coded 0 tokens). Now filled from delivered tokens in Postgres.
5. **API-key revocation race:** a request that read Postgres just before a rotation committed could write the old key back into the cache, keeping it valid for up to 30 s. My docs had called that acceptable; the Mac's timing made the test fail every time. Fixed with a monotonic credential version checked atomically in Lua.
