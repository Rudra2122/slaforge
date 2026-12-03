# Run 20261203T052456Z_inc_worker_loss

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
| p50_ms | 35.5 | 53.9 | 86.0 | 56.6 |
| p95_ms | 57.1 | 84.5 | 149.0 | 120.0 |
| p99_ms | 70.0 | 100.3 | 185.5 | 156.4 |
| p999_ms | 79.2 | 116.6 | 222.3 | 214.3 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 3.8 | 3.3 | 3.0 | 3.3 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2390}
