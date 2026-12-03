# Run 20261202T174703Z_m3_soak_3h

- target: **v2**, backend_mode: **simulated**, commit `3be222e333`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 10800.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 15.0 | 40.0 | 24.9 | 79.9 |
| success_rps | 15.0 | 40.0 | 24.9 | 79.9 |
| sla_compliant_goodput_rps | 15.0 | 40.0 | 24.9 | 79.9 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 32.3 | 50.6 | 84.4 | 53.5 |
| p95_ms | 50.7 | 83.7 | 145.6 | 119.6 |
| p99_ms | 61.5 | 102.5 | 179.1 | 156.3 |
| p999_ms | 86.2 | 145.0 | 241.2 | 214.2 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.6 | 2.6 | 2.6 | 2.6 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 863015}
