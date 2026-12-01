# Remaining limitations (honest list)

"Fail-proof" is not a property any distributed system has. This is what V2 does **not** guarantee or has **not** validated.

## Not implemented
- **Real inference measurements.** `RealBackend` (HF transformers, actual token IDs, stop-on-cancel, TTFT) is written but has never run: no model weights in the test environment. Token-accounting tests on real tokenizers (code, multilingual, special tokens, early EOS) are not done.
- **Model quality evaluation.** The router prefers the large model by configuration, not by measured quality. Experiment C measures deadlines and goodput only.
- **Separate model-serving processes.** Each API process has its own scheduler and (in REAL mode) would load its own model copy. With real models, run `API_WORKERS=1` or build the gateway/model-server split.
- **OpenTelemetry tracing.** Per-request stage timestamps in Postgres + structured logs instead.
- **AI performance investigator** (plan item 40): not built.
- **Dashboard investigation console**: Grafana dashboard updated to the new metrics; no drill-down app.
- **CompilerBench profile import** (item 37): not built.
- **Soak / thermal / sustained runs**: not run. Longest run is 40 s.
- **Power telemetry on the M3**: collector and integrator exist and are unit-tested on a *synthetic* plist; never run on real hardware.

## Guarantees with stated limits
- **Revocation** is immediate in the common case; worst case is `AUTH_CACHE_TTL_S` (30 s) because of a cache-repopulation race. Use `STRICT_REVOCATION=true` if that's unacceptable.
- **Analytics** is at-least-once/idempotent, not exactly-once. A Redis crash can lose ≈1 s of already-published stream entries (AOF everysec); outcomes remain in `request_events`.
- **Admission state** (Redis) is not durable; a Redis restart refills every bucket.
- **Circuit breakers are per process**; with W workers it takes up to W×threshold failures to open them all.
- **Router latency estimates are per process** and segmented coarsely (4×4 buckets); no hysteresis.
- **`completion_not_persisted`**: inference ran but wasn't billed. The idempotency key stays "in progress" until the lease expires (deadline + 30 s).
- **Single node**: one Postgres, one Redis. Not highly available; no backup *restore* drill performed.
- **Cost of durability**: V2 does two Postgres transactions per request. In experiment A, V2-noop has higher latency than V1 at every load point measured (see BENCHMARK_RESULTS.md). That is the price of not losing records or money, and it is reported, not hidden.

## Not validated (see FAILURE_VALIDATION.md for the full table)
Redis process kill/restart, SIGKILL of a real Gunicorn worker mid-request, Postgres restore from backup, disk-full, histogram percentile error vs raw, real-model cancellation latency.
