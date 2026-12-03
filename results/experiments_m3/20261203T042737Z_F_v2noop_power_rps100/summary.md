# Run 20261203T042737Z_F_v2noop_power_rps100

- target: **v2**, backend_mode: **noop**, commit `5c4dbb607c`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 60.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 19.6 | 49.5 | 30.4 | 99.5 |
| success_rps | 19.6 | 49.5 | 30.4 | 99.5 |
| sla_compliant_goodput_rps | 19.6 | 49.5 | 30.4 | 99.5 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 6.9 | 7.0 | 7.0 | 7.0 |
| p95_ms | 13.5 | 13.5 | 13.8 | 13.6 |
| p99_ms | 17.6 | 19.0 | 18.3 | 18.3 |
| p999_ms | 53.0 | 33.5 | 45.1 | 45.5 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.8 | 2.3 | 2.2 | 2.1 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 5973}
