# Run 20261203T033652Z_inc_batch_overload

- target: **v2**, backend_mode: **simulated**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '75'}, 'duration_s': 30.0, 'seed': 7, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 15.8 | 40.6 | 75.9 | 132.3 |
| success_rps | 15.8 | 40.6 | 75.9 | 132.3 |
| sla_compliant_goodput_rps | 15.8 | 40.6 | 75.9 | 132.3 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 29.4 | 47.5 | 79.9 | 61.4 |
| p95_ms | 50.9 | 82.0 | 138.8 | 128.4 |
| p99_ms | 75.9 | 99.8 | 172.3 | 158.8 |
| p999_ms | 96.3 | 139.1 | 197.7 | 194.0 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 13.0 | 25.1 | 9.5 | 16.0 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 3969}
