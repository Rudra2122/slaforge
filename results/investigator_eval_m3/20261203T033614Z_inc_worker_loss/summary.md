# Run 20261203T033614Z_inc_worker_loss

- target: **v2**, backend_mode: **simulated**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 7, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 15.8 | 40.6 | 25.8 | 82.2 |
| success_rps | 15.8 | 40.6 | 25.8 | 82.2 |
| sla_compliant_goodput_rps | 15.8 | 40.6 | 25.8 | 82.2 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 32.8 | 54.2 | 87.3 | 56.6 |
| p95_ms | 55.4 | 93.0 | 155.8 | 128.3 |
| p99_ms | 94.2 | 126.6 | 209.1 | 169.8 |
| p999_ms | 116.1 | 155.3 | 252.4 | 236.3 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 18.8 | 9.0 | 7.5 | 10.3 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2466}
