# Run 20261203T051424Z_inc_batch_overload

- target: **v2**, backend_mode: **simulated**, commit `972fcedbe7`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '75'}, 'duration_s': 30.0, 'seed': 23, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 14.5 | 41.8 | 74.5 | 130.8 |
| success_rps | 14.5 | 41.8 | 74.5 | 130.8 |
| sla_compliant_goodput_rps | 14.5 | 41.8 | 74.5 | 130.8 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 31.5 | 47.9 | 79.8 | 60.9 |
| p95_ms | 51.5 | 78.0 | 134.9 | 125.1 |
| p99_ms | 62.6 | 101.7 | 164.0 | 155.5 |
| p999_ms | 81.5 | 114.9 | 211.3 | 204.9 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 3.2 | 3.6 | 3.2 | 3.4 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 3923}
