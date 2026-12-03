# Run 20261203T032734Z_C_route_adaptive_quality_first

- target: **v2**, backend_mode: **simulated**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '20', 'standard': '60'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | ALL |
|---|---|---|---|
| offered_rps | 19.9 | 59.8 | 79.7 |
| success_rps | 19.9 | 55.3 | 75.2 |
| sla_compliant_goodput_rps | 19.9 | 55.2 | 75.2 |
| success_rate | 1.0000 | 0.9251 | 0.9438 |
| p50_ms | 33.7 | 72.3 | 55.7 |
| p95_ms | 55.4 | 1,888.2 | 1,865.7 |
| p99_ms | 66.4 | 1,949.2 | 1,942.4 |
| p999_ms | 100.1 | 1,993.9 | 1,991.1 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 0 | 179 | 179 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 6.1 | 5.3 | 5.6 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 122, 'TIMED_OUT': 11, 'COMPLETED': 3008, 'REJECTED': 46}
