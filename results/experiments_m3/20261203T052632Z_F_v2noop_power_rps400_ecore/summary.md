# Run 20261203T052632Z_F_v2noop_power_rps400_ecore

- target: **v2**, backend_mode: **noop**, commit `13d98d62b1`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '80', 'standard': '200', 'batch': '120'}, 'duration_s': 60.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator loop lag p99 2296.1 ms >= 50 ms (add --gen-procs)
- **saturated:** server saturated: requests waited up to p99 517569 ms for one of 2000 in-flight slots (latency still counted from intended send)

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 79.6 | 200.8 | 119.8 | 400.2 |
| success_rps | 79.5 | 200.8 | 119.8 | 400.2 |
| sla_compliant_goodput_rps | 0.0 | 0.6 | 119.8 | 120.4 |
| success_rate | 0.9998 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 284,493.6 | 285,600.6 | 288,547.5 | 286,556.6 |
| p95_ms | 549,676.6 | 549,966.0 | 549,580.7 | 549,821.6 |
| p99_ms | 563,667.4 | 564,890.4 | 564,338.2 | 564,499.4 |
| p999_ms | 575,247.0 | 577,097.1 | 576,719.7 | 576,111.8 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 1 | 0 | 0 | 1 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 517,272.9 | 517,285.4 | 519,077.6 | 517,700.3 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 1, 'COMPLETED': 24012}
