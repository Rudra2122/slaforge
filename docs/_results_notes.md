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
