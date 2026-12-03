# Run 20261203T042632Z_F_v2noop_power_rps50

- target: **v2**, backend_mode: **noop**, commit `5c4dbb607c`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '10', 'standard': '25', 'batch': '15'}, 'duration_s': 60.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 10.0 | 24.9 | 14.6 | 49.5 |
| success_rps | 10.0 | 24.9 | 14.6 | 49.5 |
| sla_compliant_goodput_rps | 10.0 | 24.9 | 14.6 | 49.5 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 12.0 | 12.1 | 12.1 | 12.1 |
| p95_ms | 17.4 | 17.3 | 17.8 | 17.4 |
| p99_ms | 19.7 | 21.5 | 20.8 | 20.8 |
| p999_ms | 36.2 | 29.3 | 27.4 | 30.5 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.2 | 2.2 | 2.5 | 2.3 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2972}
