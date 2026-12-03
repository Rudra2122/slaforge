# Run 20261203T031725Z_R_v2noop_rps100_r2

- target: **v2**, backend_mode: **noop**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 2, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 19.6 | 50.7 | 29.3 | 99.6 |
| success_rps | 19.6 | 50.7 | 29.3 | 99.6 |
| sla_compliant_goodput_rps | 19.6 | 50.7 | 29.3 | 99.6 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 7.2 | 7.2 | 7.2 | 7.2 |
| p95_ms | 14.4 | 14.7 | 14.9 | 14.7 |
| p99_ms | 19.3 | 18.7 | 19.1 | 19.0 |
| p999_ms | 21.7 | 29.0 | 46.0 | 34.8 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.0 | 1.9 | 2.3 | 2.1 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2987}
