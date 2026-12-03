# Run 20261203T052416Z_inc_unrelated_change

- target: **v2**, backend_mode: **simulated**, commit `13d98d62b1`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 41, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 14.2 | 40.3 | 25.2 | 79.7 |
| success_rps | 14.2 | 40.3 | 25.2 | 79.7 |
| sla_compliant_goodput_rps | 14.2 | 40.3 | 25.2 | 79.7 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 85.7 | 185.4 | 506.4 | 201.5 |
| p95_ms | 150.1 | 352.3 | 1,472.0 | 1,196.6 |
| p99_ms | 183.7 | 434.1 | 1,707.4 | 1,565.9 |
| p999_ms | 209.7 | 559.2 | 1,889.5 | 1,813.3 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 3.5 | 3.9 | 4.8 | 4.4 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2390}
