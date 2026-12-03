# Run 20261203T052137Z_inc_redis_slowdown

- target: **v2**, backend_mode: **simulated**, commit `13d98d62b1`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 41, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 14.2 | 40.3 | 25.2 | 79.7 |
| success_rps | 14.2 | 40.3 | 25.2 | 79.7 |
| sla_compliant_goodput_rps | 14.2 | 40.3 | 25.2 | 79.7 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 51.5 | 67.3 | 99.9 | 70.5 |
| p95_ms | 71.2 | 99.6 | 160.1 | 135.5 |
| p99_ms | 83.5 | 115.6 | 185.4 | 167.7 |
| p999_ms | 90.4 | 141.1 | 229.5 | 191.2 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 3.7 | 3.4 | 3.0 | 3.3 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2390}
