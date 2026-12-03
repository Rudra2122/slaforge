# Run 20261203T031231Z_A_v2noop_rps300

- target: **v2**, backend_mode: **noop**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '60', 'standard': '150', 'batch': '90'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 59.6 | 149.7 | 90.1 | 299.4 |
| success_rps | 59.6 | 149.7 | 90.1 | 299.4 |
| sla_compliant_goodput_rps | 59.6 | 149.7 | 90.1 | 299.4 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 5.2 | 5.3 | 5.2 | 5.2 |
| p95_ms | 7.7 | 8.0 | 7.5 | 7.8 |
| p99_ms | 10.3 | 11.1 | 10.4 | 10.7 |
| p999_ms | 49.1 | 53.1 | 54.6 | 59.0 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.1 | 2.1 | 2.1 | 2.1 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 8981}
