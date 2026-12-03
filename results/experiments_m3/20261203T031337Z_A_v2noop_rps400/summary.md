# Run 20261203T031337Z_A_v2noop_rps400

- target: **v2**, backend_mode: **noop**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '80', 'standard': '200', 'batch': '120'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 79.6 | 199.9 | 119.8 | 399.3 |
| success_rps | 79.6 | 199.9 | 119.8 | 399.3 |
| sla_compliant_goodput_rps | 79.6 | 199.9 | 119.8 | 399.3 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 4.4 | 4.5 | 4.5 | 4.5 |
| p95_ms | 8.1 | 8.5 | 8.1 | 8.3 |
| p99_ms | 38.2 | 48.7 | 58.0 | 49.6 |
| p999_ms | 91.9 | 147.6 | 160.5 | 153.8 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 4.5 | 5.3 | 5.7 | 5.4 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 11979}
