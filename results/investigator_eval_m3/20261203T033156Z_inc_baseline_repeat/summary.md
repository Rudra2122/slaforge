# Run 20261203T033156Z_inc_baseline_repeat

- target: **v2**, backend_mode: **simulated**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 14.9 | 39.0 | 25.6 | 79.5 |
| success_rps | 14.9 | 39.0 | 25.6 | 79.5 |
| sla_compliant_goodput_rps | 14.9 | 39.0 | 25.6 | 79.5 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 36.5 | 53.9 | 84.0 | 57.1 |
| p95_ms | 57.5 | 89.6 | 157.7 | 132.8 |
| p99_ms | 173.2 | 281.1 | 300.7 | 275.6 |
| p999_ms | 289.9 | 415.8 | 380.2 | 397.7 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 4.7 | 6.9 | 5.6 | 6.0 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2386}
