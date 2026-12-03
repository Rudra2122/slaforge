# Run 20261203T031125Z_A_v2noop_rps250

- target: **v2**, backend_mode: **noop**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '50', 'standard': '125', 'batch': '75'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 48.8 | 124.9 | 75.0 | 248.7 |
| success_rps | 48.8 | 124.9 | 75.0 | 248.7 |
| sla_compliant_goodput_rps | 48.8 | 124.9 | 75.0 | 248.7 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 5.7 | 5.7 | 5.7 | 5.7 |
| p95_ms | 8.7 | 9.2 | 8.6 | 9.0 |
| p99_ms | 11.6 | 14.1 | 12.3 | 13.3 |
| p999_ms | 36.7 | 71.1 | 60.4 | 64.1 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.4 | 1.4 | 1.4 | 1.4 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 7462}
