# Run 20261202T164457Z_m3_real_preempt_token

- target: **v2**, backend_mode: **real**, commit `bc49111d13`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '0.3', 'standard': '0.3'}, 'duration_s': 180.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'max_tokens': {'realtime': '16', 'standard': '64'}}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | ALL |
|---|---|---|---|
| offered_rps | 0.3 | 0.3 | 0.6 |
| success_rps | 0.3 | 0.3 | 0.6 |
| sla_compliant_goodput_rps | 0.3 | 0.3 | 0.6 |
| success_rate | 0.8750 | 0.9615 | 0.9167 |
| p50_ms | 283.4 | 909.0 | 831.8 |
| p95_ms | 327.8 | 1,627.4 | 1,341.4 |
| p99_ms | 361.6 | 1,767.7 | 1,683.1 |
| p999_ms | 376.1 | 1,843.9 | 1,835.4 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 7 | 2 | 9 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.6 | 1.6 | 1.6 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 9, 'COMPLETED': 99}
