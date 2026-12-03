# Run 20261202T161638Z_m3_real_sized_reserved

- target: **v2**, backend_mode: **real**, commit `aa15e90340`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '0.3', 'standard': '0.3'}, 'duration_s': 180.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'max_tokens': {'realtime': '16', 'standard': '64'}}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | ALL |
|---|---|---|---|
| offered_rps | 0.3 | 0.3 | 0.6 |
| success_rps | 0.2 | 0.3 | 0.5 |
| sla_compliant_goodput_rps | 0.2 | 0.3 | 0.5 |
| success_rate | 0.7143 | 0.9808 | 0.8426 |
| p50_ms | 276.9 | 889.3 | 860.1 |
| p95_ms | 335.3 | 1,339.0 | 1,083.3 |
| p99_ms | 336.6 | 1,692.4 | 1,620.8 |
| p999_ms | 336.7 | 1,773.0 | 1,765.8 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 16 | 1 | 17 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.6 | 1.5 | 1.6 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 17, 'COMPLETED': 91}
