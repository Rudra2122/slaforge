# Run 20261203T033353Z_inc_db_pool_exhaustion

- target: **v2**, backend_mode: **simulated**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 7, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 15.8 | 40.6 | 25.8 | 82.2 |
| success_rps | 7.8 | 38.7 | 25.7 | 72.3 |
| sla_compliant_goodput_rps | 6.0 | 28.8 | 25.7 | 60.6 |
| success_rate | 0.4947 | 0.9532 | 0.9974 | 0.8792 |
| p50_ms | 279.3 | 680.4 | 851.9 | 492.2 |
| p95_ms | 738.8 | 3,645.7 | 3,805.0 | 3,694.4 |
| p99_ms | 867.6 | 3,782.4 | 4,026.1 | 3,899.6 |
| p999_ms | 884.3 | 5,394.2 | 5,710.2 | 5,699.4 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 239 | 57 | 2 | 298 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 5.5 | 5.8 | 5.1 | 5.6 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 4, 'EXPIRED': 282, 'COMPLETED': 2168}
