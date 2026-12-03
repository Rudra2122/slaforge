# Run 20261203T030914Z_A_v2noop_rps150

- target: **v2**, backend_mode: **noop**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '30', 'standard': '75', 'batch': '45'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 29.4 | 74.9 | 44.7 | 149.0 |
| success_rps | 29.4 | 74.9 | 44.7 | 149.0 |
| sla_compliant_goodput_rps | 29.4 | 74.9 | 44.7 | 149.0 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 7.4 | 7.5 | 7.4 | 7.4 |
| p95_ms | 15.3 | 15.6 | 15.8 | 15.6 |
| p99_ms | 22.1 | 22.3 | 23.3 | 22.4 |
| p999_ms | 38.5 | 62.4 | 49.9 | 61.5 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.8 | 3.0 | 2.8 | 2.9 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 4471}
