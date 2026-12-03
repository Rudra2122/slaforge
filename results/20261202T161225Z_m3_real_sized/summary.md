# Run 20261202T161225Z_m3_real_sized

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
| p50_ms | 278.1 | 898.6 | 855.9 |
| p95_ms | 331.9 | 1,416.8 | 1,084.9 |
| p99_ms | 351.9 | 1,672.1 | 1,628.2 |
| p999_ms | 355.9 | 1,721.6 | 1,717.2 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 16 | 1 | 17 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.7 | 1.4 | 1.7 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 17, 'COMPLETED': 91}
