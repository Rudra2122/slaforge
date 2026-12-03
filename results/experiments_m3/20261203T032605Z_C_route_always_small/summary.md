# Run 20261203T032605Z_C_route_always_small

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
| p50_ms | 35.1 | 51.8 | 47.0 |
| p95_ms | 56.4 | 82.5 | 79.2 |
| p99_ms | 68.5 | 99.6 | 98.1 |
| p999_ms | 85.0 | 115.9 | 115.4 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 3.4 | 3.5 | 3.4 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 3187}
