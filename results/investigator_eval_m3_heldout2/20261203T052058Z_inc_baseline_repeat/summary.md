# Run 20261203T052058Z_inc_baseline_repeat

- target: **v2**, backend_mode: **simulated**, commit `13d98d62b1`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 9, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 15.4 | 39.6 | 25.3 | 80.3 |
| success_rps | 15.4 | 39.6 | 25.3 | 80.3 |
| sla_compliant_goodput_rps | 15.4 | 39.6 | 25.3 | 80.3 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 34.7 | 51.0 | 84.0 | 53.9 |
| p95_ms | 54.3 | 79.5 | 146.3 | 119.8 |
| p99_ms | 66.0 | 94.6 | 174.6 | 153.6 |
| p999_ms | 82.7 | 123.1 | 192.3 | 180.7 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 3.5 | 3.3 | 3.1 | 3.3 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2408}
