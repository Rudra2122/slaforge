# Run 20261203T032819Z_C_route_adaptive_small_first

- target: **v2**, backend_mode: **simulated**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '20', 'standard': '60'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | ALL |
|---|---|---|---|
| offered_rps | 19.9 | 59.8 | 79.7 |
| success_rps | 19.9 | 59.8 | 79.7 |
| sla_compliant_goodput_rps | 19.9 | 59.8 | 79.7 |
| success_rate | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 34.9 | 50.8 | 46.2 |
| p95_ms | 54.9 | 82.4 | 79.9 |
| p99_ms | 65.4 | 98.9 | 96.2 |
| p999_ms | 85.4 | 116.0 | 115.7 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.8 | 3.4 | 3.3 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 3187}
