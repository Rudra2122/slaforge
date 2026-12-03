# Run 20261203T051122Z_inc_db_pool_exhaustion

- target: **v2**, backend_mode: **simulated**, commit `972fcedbe7`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 23, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 14.5 | 41.8 | 26.0 | 82.3 |
| success_rps | 5.5 | 35.6 | 25.7 | 66.8 |
| sla_compliant_goodput_rps | 4.4 | 28.0 | 25.7 | 58.1 |
| success_rate | 0.3779 | 0.8502 | 0.9897 | 0.8113 |
| p50_ms | 277.0 | 1,210.6 | 1,378.1 | 989.0 |
| p95_ms | 504.4 | 3,806.4 | 3,982.5 | 3,881.2 |
| p99_ms | 810.9 | 3,915.5 | 5,036.0 | 4,072.7 |
| p999_ms | 899.9 | 5,792.8 | 5,878.9 | 5,830.3 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 270 | 188 | 8 | 466 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 6.3 | 7.0 | 6.5 | 6.8 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 2, 'EXPIRED': 433, 'COMPLETED': 2003}
