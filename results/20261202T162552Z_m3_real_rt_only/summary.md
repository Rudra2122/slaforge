# Run 20261202T162552Z_m3_real_rt_only

- target: **v2**, backend_mode: **real**, commit `5ddb197db2`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '0.3'}, 'duration_s': 180.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'max_tokens': {'realtime': '16'}}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | ALL |
|---|---|---|
| offered_rps | 0.3 | 0.3 |
| success_rps | 0.3 | 0.3 |
| sla_compliant_goodput_rps | 0.3 | 0.3 |
| success_rate | 0.9286 | 0.9286 |
| p50_ms | 288.1 | 288.1 |
| p95_ms | 355.1 | 355.1 |
| p99_ms | 397.9 | 397.9 |
| p999_ms | 407.1 | 407.1 |
| admission_rejections | 0 | 0 |
| server_errors_5xx | 4 | 4 |
| connection_errors | 0 | 0 |
| dispatch_lag_p99_ms | 1.9 | 1.9 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 4, 'COMPLETED': 52}
