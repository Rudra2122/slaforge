# Run 20261203T035055Z_drill_populate

- target: **v2**, backend_mode: **simulated**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '20', 'standard': '40', 'batch': '20'}, 'duration_s': 20.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 20.5 | 38.5 | 19.4 | 78.5 |
| success_rps | 20.5 | 38.5 | 19.4 | 78.5 |
| sla_compliant_goodput_rps | 20.5 | 38.5 | 19.4 | 78.5 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 33.5 | 50.2 | 80.3 | 50.1 |
| p95_ms | 56.5 | 80.5 | 144.9 | 115.2 |
| p99_ms | 100.2 | 114.7 | 173.0 | 148.9 |
| p999_ms | 127.0 | 139.3 | 187.2 | 181.1 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 4.7 | 6.7 | 8.1 | 6.7 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 1569}
