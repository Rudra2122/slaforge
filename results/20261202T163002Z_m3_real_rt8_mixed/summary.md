# Run 20261202T163002Z_m3_real_rt8_mixed

- target: **v2**, backend_mode: **real**, commit `5ddb197db2`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '0.3', 'standard': '0.3'}, 'duration_s': 180.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'max_tokens': {'realtime': '8', 'standard': '64'}}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | ALL |
|---|---|---|---|
| offered_rps | 0.3 | 0.3 | 0.6 |
| success_rps | 0.2 | 0.3 | 0.5 |
| sla_compliant_goodput_rps | 0.2 | 0.3 | 0.5 |
| success_rate | 0.8036 | 0.9808 | 0.8889 |
| p50_ms | 182.2 | 897.1 | 851.1 |
| p95_ms | 283.7 | 1,345.9 | 1,056.9 |
| p99_ms | 329.1 | 1,669.5 | 1,636.5 |
| p999_ms | 345.6 | 1,702.6 | 1,699.3 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 11 | 1 | 12 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.6 | 1.4 | 1.5 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 12, 'COMPLETED': 96}
