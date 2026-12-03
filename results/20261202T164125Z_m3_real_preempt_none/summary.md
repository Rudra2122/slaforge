# Run 20261202T164125Z_m3_real_preempt_none

- target: **v2**, backend_mode: **real**, commit `bc49111d13`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '0.3', 'standard': '0.3'}, 'duration_s': 180.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'max_tokens': {'realtime': '16', 'standard': '64'}}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | ALL |
|---|---|---|---|
| offered_rps | 0.3 | 0.3 | 0.6 |
| success_rps | 0.2 | 0.3 | 0.5 |
| sla_compliant_goodput_rps | 0.2 | 0.3 | 0.5 |
| success_rate | 0.6786 | 0.9808 | 0.8241 |
| p50_ms | 323.1 | 1,003.9 | 886.4 |
| p95_ms | 387.2 | 1,611.7 | 1,313.5 |
| p99_ms | 390.8 | 1,809.3 | 1,753.5 |
| p999_ms | 391.8 | 1,875.5 | 1,869.9 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 18 | 1 | 19 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.8 | 1.6 | 1.8 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 19, 'COMPLETED': 89}
