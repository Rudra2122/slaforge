# Run 20261202T061046Z_inc_worker_loss

- target: **v2**, backend_mode: **simulated**, commit `b22be81cd1` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 21, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 14.7 | 39.6 | 25.4 | 79.7 |
| success_rps | 14.7 | 39.6 | 25.4 | 79.7 |
| sla_compliant_goodput_rps | 14.7 | 39.6 | 25.4 | 79.7 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 30.0 | 48.3 | 82.2 | 51.5 |
| p95_ms | 51.0 | 83.4 | 145.5 | 116.9 |
| p99_ms | 76.5 | 110.2 | 199.8 | 160.4 |
| p999_ms | 114.3 | 151.8 | 274.9 | 257.4 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.1 | 2.1 | 2.1 | 2.1 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2391}
