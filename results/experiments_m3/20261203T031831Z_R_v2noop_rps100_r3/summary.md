# Run 20261203T031831Z_R_v2noop_rps100_r3

- target: **v2**, backend_mode: **noop**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 3, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 21.1 | 49.2 | 29.8 | 100.1 |
| success_rps | 21.1 | 49.2 | 29.8 | 100.1 |
| sla_compliant_goodput_rps | 21.1 | 49.2 | 29.8 | 100.1 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 8.1 | 8.0 | 8.0 | 8.0 |
| p95_ms | 16.6 | 16.0 | 16.0 | 16.2 |
| p99_ms | 20.9 | 21.8 | 21.7 | 21.7 |
| p999_ms | 36.8 | 43.4 | 24.8 | 43.3 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 3.2 | 3.3 | 3.0 | 3.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 3002}
