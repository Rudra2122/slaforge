# Run 20261203T051043Z_inc_db_slowdown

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
| p50_ms | 67.4 | 83.9 | 117.7 | 87.7 |
| p95_ms | 89.4 | 118.0 | 173.9 | 149.4 |
| p99_ms | 101.1 | 137.0 | 200.8 | 180.9 |
| p999_ms | 119.6 | 156.0 | 258.0 | 217.5 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 5.0 | 3.6 | 3.6 | 3.8 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2469}
