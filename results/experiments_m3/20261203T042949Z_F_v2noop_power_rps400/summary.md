# Run 20261203T042949Z_F_v2noop_power_rps400

- target: **v2**, backend_mode: **noop**, commit `5c4dbb607c`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '80', 'standard': '200', 'batch': '120'}, 'duration_s': 60.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 79.6 | 200.8 | 119.8 | 400.2 |
| success_rps | 79.6 | 200.8 | 119.8 | 400.2 |
| sla_compliant_goodput_rps | 79.6 | 200.8 | 119.8 | 400.2 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 4.3 | 4.3 | 4.3 | 4.3 |
| p95_ms | 6.4 | 6.6 | 6.4 | 6.5 |
| p99_ms | 10.4 | 10.3 | 9.5 | 10.2 |
| p999_ms | 23.3 | 27.4 | 28.0 | 27.4 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.2 | 1.2 | 1.1 | 1.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 24013}
