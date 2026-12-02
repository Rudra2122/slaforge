# Run 20261202T061128Z_inc_batch_overload

- target: **v2**, backend_mode: **simulated**, commit `b22be81cd1` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '75'}, 'duration_s': 30.0, 'seed': 21, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 14.7 | 39.6 | 77.0 | 131.3 |
| success_rps | 14.7 | 39.6 | 77.0 | 131.3 |
| sla_compliant_goodput_rps | 14.7 | 39.6 | 77.0 | 131.3 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 33.0 | 50.5 | 82.6 | 64.6 |
| p95_ms | 55.4 | 84.5 | 140.1 | 132.0 |
| p99_ms | 81.4 | 101.7 | 171.1 | 159.7 |
| p999_ms | 94.7 | 123.8 | 211.8 | 209.5 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.7 | 2.7 | 2.5 | 2.6 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 3940}
