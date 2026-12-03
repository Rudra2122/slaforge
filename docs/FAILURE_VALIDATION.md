# Failure validation tracker

An item is ✅ only if a test **exists and was executed** against real Postgres 16 + Redis 7
(`pytest tests` → 130 passed, repeated runs; race-sensitive tests repeated 15–40×).
🟡 = partially covered (what's missing is stated). ❌ = not validated.

## Authentication and security
| Scenario | Status | Test |
|---|---|---|
| Invalid API key | ✅ | `security/test_tenant_authorization.py::test_missing_invalid_keys` |
| Missing API key | ✅ | same |
| Revoked API key (even while cached) | ✅ | `::test_revoked_key_rejected_immediately_even_when_cached`, `::test_revoke_single_key` |
| Inactive tenant with cached credentials | ✅ | `::test_inactive_tenant_with_cached_credentials` |
| Cross-tenant metadata / usage access | ✅ | `::test_cross_tenant_access_impossible`, `::test_v1_unauthenticated_routes_are_gone` |
| Unauthorized tenant creation | ✅ | `::test_admin_endpoints_require_admin_key` |
| Credential exposure in API responses | ✅ | `::test_credentials_never_returned_after_creation` |
| Plaintext key in Postgres/Redis | ✅ | `::test_plaintext_key_never_stored_in_postgres_or_redis` |
| Oversized request body | ✅ | `security/test_input_validation.py::test_body_size_limit` |
| Invalid / negative token limits | ✅ | `::test_validation_matrix`, `unit/test_components.py::test_inference_request_rejects` |
| Invalid / non-finite budget values | ✅ | `::test_invalid_tenant_configuration`, `::test_tenant_budget_rejects_nonfinite` |
| Credential rotation during concurrent requests | ✅ | `::test_self_rotation_during_concurrent_requests` (no 5xx; old key dead after) |
| Auth cache hit issues zero DB queries | ✅ | `::test_auth_cache_hit_does_zero_db_queries` |
| Revocation is immediate, incl. stale cache write-back race | ✅ | `::test_stale_cache_write_back_after_rotation_is_rejected` (deterministic replay), `::test_self_rotation_during_concurrent_requests` (30/30 repeats). Redis-down-during-rotation still bounded by TTL. |

## Admission and scheduling
| Scenario | Status | Test |
|---|---|---|
| Empty bucket rejects | ✅ | `concurrency/test_atomic_admission.py::test_empty_bucket_rejects_with_retry_after` |
| Partial refill (plan example 20/30) | ✅ | `::test_partial_refill_matches_plan_example` |
| Full bucket enforces burst | ✅ | `::test_full_bucket_enforces_burst` |
| 4 concurrent workers, no excess admission | ✅ | `::test_concurrent_four_workers_no_excess_admission` (1000 calls, exactly 100 admitted) |
| Rejected request does not consume | ✅ | `::test_rejected_requests_do_not_consume`, `::test_token_workload_quota_atomic_with_rate` |
| Independent tenants | ✅ | `::test_independent_tenants` |
| Redis unavailable → fail closed | ✅ | `::test_redis_unavailable_fails_closed`, `failure/test_failures.py::test_redis_outage_fails_closed` |
| Clock moves backwards | ✅ | `::test_clock_backwards_creates_no_tokens` |
| Per-tenant concurrency limit + release | ✅ | `::test_concurrency_lease_limit_and_release`, `integration/...::test_tenant_concurrency_limit_end_to_end` |
| Global concurrency limit | ✅ | `::test_global_concurrency_limit` |
| Abandoned lease expires | ✅ | `::test_abandoned_lease_expires` |
| Bounded execution concurrency | ✅ | `unit/test_scheduler.py::test_bounded_concurrency` |
| Reserved realtime slots under batch flood | ✅ | `::test_reserved_slots_protect_realtime_from_batch_flood` |
| Strict realtime priority / DRR 3:1 | ✅ | `::test_realtime_served_before_queued_batch`, `::test_drr_weights_standard_over_batch` |
| Queue full → bounded rejection + release | ✅ | `::test_queue_full_rejects`, `failure/...::test_queue_full_rejects_and_releases` |
| Deadline expiry in queue / infeasible at dispatch | ✅ | `::test_deadline_expires_in_queue_and_frees_nothing`, `::test_infeasible_job_expired_at_dispatch_not_run` |
| Noisy neighbour (system level) | ✅ | experiment B (docs/BENCHMARK_RESULTS.md) — measured, not a unit test |

## Accounting and persistence
| Scenario | Status | Test |
|---|---|---|
| Concurrent reservations never overspend (plan 25×$0.10 vs $1) | ✅ | `concurrency/test_concurrent_budget.py::test_concurrent_reservations_never_overspend` |
| Duplicate settlement / concurrent double completion | ✅ | `::test_duplicate_settlement_is_rejected_and_charged_once`, `::test_concurrent_double_completion_race_charges_once` |
| Abandoned reservation + zombie completion fenced | ✅ | `::test_abandoned_reservation_reconciled_and_late_completion_fenced` |
| Actual cost > estimate | ✅ | `::test_actual_cost_exceeding_reservation_is_capped_and_flagged` |
| Monthly rollover | ✅ | `::test_monthly_rollover_creates_new_period_with_same_budget` |
| Billing-period boundary | ✅ | `::test_settlement_goes_to_reservation_period_across_boundary` |
| Transaction failure mid-completion | ✅ | `::test_transaction_failure_leaves_no_partial_state` |
| DB CHECK invariant | ✅ | `::test_db_check_constraint_is_last_line_of_defence` |
| Idempotency: replay, mismatch, per-tenant scope, concurrent duplicates | ✅ | `integration/test_inference_api.py::test_idempotent_*`, `::test_concurrent_same_idempotency_key_single_charge`, `concurrency/...::test_duplicate_idempotency_key_race` |
| Budget exhaustion end-to-end | ✅ | `::test_budget_exhaustion_returns_402_and_never_overspends` |
| Event: after publish, before consume → pending | ✅ | `failure/test_event_persistence.py::test_db_failure_during_consume_leaves_events_pending` |
| Event: after commit, before ACK → replay w/o duplicates | ✅ | `::test_crash_after_commit_before_ack_replays_without_duplicates` |
| Consumer crash → another consumer claims | ✅ | same test (XAUTOCLAIM by `survivor`) |
| Publisher crash after XADD before mark | ✅ | `::test_publisher_crash_after_xadd_before_mark_is_deduplicated` |
| Malformed event → quarantine | ✅ | `::test_malformed_event_quarantined` |
| Poison event → dead-letter after N deliveries | ✅ | `::test_poison_message_dead_lettered_after_max_deliveries` |
| PostgreSQL unavailable → backlog retained | ✅ | `::test_db_failure_during_consume_leaves_events_pending` |
| Redis restart | ✅ | `benchmarks/restore_drill.py`: 1,000 stream entries survive SHUTDOWN + restart (AOF); full Redis FLUSH → API keeps serving, consumer group recreated (`results/restore_drill/`). `kill -9` loss window (≤1 s) is documented, not measured |
| Real SIGKILL of an API worker mid-request | ✅ | `run_bench --kill-worker-at`: in-flight requests on the killed worker → EXPIRED (lease_expired), charge 0, reservations released, full reconciliation ✅ (`results/crash_drill/`) |
| Backup **restore** drill | ✅ | pg_dump → DROP DATABASE → pg_restore; row counts, ledger sha256 and period balances identical; API serves + bills on the restored DB (`results/restore_drill/`) |

## Routing and inference
| Scenario | Status | Test |
|---|---|---|
| Measured (not hardcoded) latency | ✅ | `integration/...::test_success_path_is_measured_charged_and_reconciled` |
| Feasible-preferred / fallback / no-feasible reject | ✅ | `unit/test_components.py::test_router_*` |
| Cold-start estimate cannot permanently block a model | ✅ | `failure/test_failures.py::test_cold_start_does_not_trap_a_model` |
| Breaker open → failover | ✅ | `failure/test_failures.py::test_breaker_opens_then_router_fails_over` |
| Both backends down → controlled 503 | ✅ | `::test_both_backends_down_controlled_503` |
| Hung backend → TIMED_OUT + stop signal | ✅ | `::test_hung_backend_times_out_and_stops` |
| Backend error → FAILED, budget released | ✅ | `::test_backend_failure_releases_budget_and_records_failed` |
| Context limit → reject, never truncate | ✅ | `security/test_input_validation.py::test_context_limit_rejected_not_truncated` |
| Client cancellation at any point | ✅ | `::test_client_cancellation_is_terminal_cancelled`, `::test_cancel_at_any_point_never_leaves_request_nonterminal` |
| Graceful shutdown | ✅ | `::test_graceful_shutdown_cancels_queued_and_settles` |
| Readiness reflects dependency failure | ✅ | `::test_readiness_reports_dependency_failure` |
| DB pool exhaustion → 503, not 500 | ✅ | `::test_db_pool_exhaustion_is_503_not_500` (regression for the one 500 seen in experiment A) |
| Real-model tokenizer counts (code, multilingual, special tokens, EOS) | ✅ | `integration/test_real_backend.py`: real trained BPE tokenizer + tiny HF Llama; billing == token IDs incl. BOS; early EOS; cancellation; API→model server→ledger. Not yet with Qwen weights |
| Model quality evaluation | ✅ | scorers unit-tested; M3: 0.5B vs 1.5B on 50 items, +0.16 (CI +0.04 to +0.28), `results/quality/m3_qwen05_vs_15`. Human review still pending |

## Telemetry and benchmarking
| Scenario | Status | Test |
|---|---|---|
| Multiprocess counter reconciliation (4 workers) | ✅ | `performance/test_metric_accuracy.py::test_four_worker_counters_reconcile` + every V2 run's `reconciliation.json` |
| Bounded label cardinality | ✅ | `integration/...::test_metrics_labels_are_bounded`, `unit/...::test_routing_reason_cardinality_is_bounded` |
| Regression gate catches: latency regression, lower capacity, fast errors, missing/NaN data, corrupt CSV, low samples, incompatible baseline | ✅ | `performance/test_regression_gate.py` (11 tests) |
| Generator-bottleneck detection | ✅ | `openloop.py` flags runs with dispatch-lag p99 ≥ 50 ms as invalid |
| Power parser / integrator / exporter | ✅ | synthetic plist tests + M3 30-min run: 98 % sample coverage, 3.5 J/request, 88 mJ/token (`…171526Z_m3_sustained_30min/power.json`) |
| Soak | ✅ 30 min / ❌ 2–4 h | Attempt 1 found 2 bugs (fixed, regression-tested); attempt 2: 143,538 requests, valid, bounded memory/backlog, exact reconciliation (`results/soak/`, `results/soak_attempt1/`). Multi-hour not run |
| Thermal | ✅ | synthetic-series tests + M3 30-min run: `no_degradation` at ~2 W. Heavy-load thermal not measured |
| Histogram percentile vs raw error | ✅ | `results/histogram_error/`: V2 buckets p95 error ≤10%; V1 buckets on the same data +454% |
| OpenTelemetry distributed tracing | ✅ | `performance/test_tracing.py`: span tree, tail sampling keeps errors, trace continues into the persistence worker, no prompt/key leakage |
| Separate model-server process | ✅ | `integration/test_model_server.py`: loaded once, cancel propagates, server-side deadline, reserved realtime slot under batch flood, server down → controlled 502 |
| Investigator labelled incidents | ✅ | `analytics_agent/evaluation/evaluate.py`: held-out 11/11 (Redis/DB slowdown, pool exhaustion, model slowdown, unrelated change, worker loss, batch overload, missing telemetry, prompt-injected logs, synthetic thermal, healthy repeat) |
| Query scale (100k/1M/10M rows) | ✅ | `benchmarks/db_scale.py` → `results/db_scale/` |
| Realtime preempts a running lower-tier generation (one accelerator) | ✅ | `unit/test_priority_gate.py`, `integration/test_real_backend.py::test_realtime_preempts_running_standard_generation[token|none]`; M3 A/B in ROOT_CAUSE_ANALYSIS Finding 4 |
