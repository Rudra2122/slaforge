# Run 20261203T033117Z_inc_baseline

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
| p50_ms | 35.1 | 52.8 | 82.5 | 55.1 |
| p95_ms | 52.3 | 83.0 | 141.5 | 116.5 |
| p99_ms | 62.2 | 96.8 | 176.0 | 151.1 |
| p999_ms | 73.4 | 118.5 | 214.3 | 198.7 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 4.3 | 3.9 | 3.7 | 3.9 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2466}
