# Run 20261203T051004Z_inc_redis_slowdown

- target: **v2**, backend_mode: **simulated**, commit `972fcedbe7`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 23, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 14.5 | 41.8 | 26.0 | 82.3 |
| success_rps | 14.5 | 41.8 | 26.0 | 82.3 |
| sla_compliant_goodput_rps | 14.5 | 41.8 | 26.0 | 82.3 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 49.9 | 68.1 | 97.4 | 71.0 |
| p95_ms | 68.7 | 100.8 | 161.1 | 132.9 |
| p99_ms | 78.2 | 113.3 | 183.6 | 170.6 |
| p999_ms | 92.5 | 129.9 | 211.4 | 197.7 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 3.9 | 5.3 | 3.5 | 5.0 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2469}
