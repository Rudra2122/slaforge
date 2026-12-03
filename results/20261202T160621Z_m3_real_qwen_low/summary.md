# Run 20261202T160621Z_m3_real_qwen_low

- target: **v2**, backend_mode: **real**, commit `7b94faa955`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'standard': '0.2'}, 'duration_s': 120.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | standard | ALL |
|---|---|---|
| offered_rps | 0.2 | 0.2 |
| success_rps | 0.1 | 0.1 |
| sla_compliant_goodput_rps | 0.1 | 0.1 |
| success_rate | 0.6667 | 0.6667 |
| p50_ms | 1,698.5 | 1,698.5 |
| p95_ms | 1,778.9 | 1,778.9 |
| p99_ms | 1,851.7 | 1,851.7 |
| p999_ms | 1,868.1 | 1,868.1 |
| admission_rejections | 0 | 0 |
| server_errors_5xx | 9 | 9 |
| connection_errors | 0 | 0 |
| dispatch_lag_p99_ms | 1.6 | 1.6 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 9, 'COMPLETED': 18}
