# Run 20261203T032649Z_C_route_always_large

- target: **v2**, backend_mode: **simulated**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '20', 'standard': '60'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | ALL |
|---|---|---|---|
| offered_rps | 19.9 | 59.8 | 79.7 |
| success_rps | 12.2 | 20.1 | 32.2 |
| sla_compliant_goodput_rps | 12.2 | 19.8 | 31.9 |
| success_rate | 0.6123 | 0.3356 | 0.4048 |
| p50_ms | 72.9 | 1,322.8 | 276.1 |
| p95_ms | 138.4 | 1,964.4 | 1,949.3 |
| p99_ms | 165.0 | 2,005.9 | 1,997.3 |
| p999_ms | 206.0 | 2,017.5 | 2,017.1 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 309 | 1,588 | 1,897 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 8.0 | 7.5 | 7.6 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 1290, 'EXPIRED': 455, 'TIMED_OUT': 23, 'REJECTED': 1419}
