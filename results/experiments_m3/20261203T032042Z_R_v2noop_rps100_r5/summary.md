# Run 20261203T032042Z_R_v2noop_rps100_r5

- target: **v2**, backend_mode: **noop**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 5, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 20.6 | 51.3 | 29.6 | 101.5 |
| success_rps | 20.6 | 51.3 | 29.6 | 101.5 |
| sla_compliant_goodput_rps | 20.6 | 51.3 | 29.6 | 101.5 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 7.8 | 7.9 | 7.9 | 7.9 |
| p95_ms | 14.9 | 15.1 | 15.1 | 15.1 |
| p99_ms | 19.2 | 19.6 | 20.4 | 19.8 |
| p999_ms | 23.0 | 26.1 | 32.2 | 27.0 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.7 | 3.1 | 2.6 | 2.9 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 3046}
