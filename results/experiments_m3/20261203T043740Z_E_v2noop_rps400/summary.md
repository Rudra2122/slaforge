# Run 20261203T043740Z_E_v2noop_rps400

- target: **v2**, backend_mode: **noop**, commit `37f4509887`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '80', 'standard': '200', 'batch': '120'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 4}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 78.4 | 199.2 | 119.2 | 396.9 |
| success_rps | 78.4 | 199.2 | 119.2 | 396.9 |
| sla_compliant_goodput_rps | 78.4 | 199.2 | 119.2 | 396.9 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 4.7 | 4.8 | 4.7 | 4.7 |
| p95_ms | 6.7 | 7.0 | 6.8 | 6.9 |
| p99_ms | 11.1 | 13.0 | 11.4 | 12.1 |
| p999_ms | 43.1 | 46.7 | 54.1 | 49.1 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.2 | 1.1 | 1.2 | 1.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 11906}
