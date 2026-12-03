# Run 20261203T031020Z_A_v2noop_rps200

- target: **v2**, backend_mode: **noop**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '40', 'standard': '100', 'batch': '60'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 39.3 | 99.1 | 60.7 | 199.1 |
| success_rps | 39.3 | 99.1 | 60.7 | 199.1 |
| sla_compliant_goodput_rps | 39.3 | 99.1 | 60.7 | 199.1 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 6.4 | 6.5 | 6.4 | 6.5 |
| p95_ms | 10.5 | 11.3 | 10.4 | 10.8 |
| p99_ms | 13.6 | 16.0 | 14.5 | 14.9 |
| p999_ms | 36.8 | 67.9 | 31.2 | 52.4 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.7 | 2.1 | 1.9 | 2.0 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 5973}
