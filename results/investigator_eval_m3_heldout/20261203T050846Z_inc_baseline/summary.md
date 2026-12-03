# Run 20261203T050846Z_inc_baseline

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
| p50_ms | 33.7 | 50.5 | 80.1 | 53.3 |
| p95_ms | 57.3 | 82.4 | 139.3 | 115.7 |
| p99_ms | 67.3 | 100.5 | 164.4 | 148.2 |
| p999_ms | 79.4 | 114.8 | 202.1 | 194.0 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 3.2 | 3.5 | 4.8 | 3.8 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2469}
