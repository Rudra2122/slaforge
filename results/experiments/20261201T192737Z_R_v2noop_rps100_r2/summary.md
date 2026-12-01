# Run 20261201T192737Z_R_v2noop_rps100_r2

- target: **v2**, backend_mode: **noop**, commit `5e663b2d92`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 2, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 19.6 | 50.7 | 29.3 | 99.6 |
| success_rps | 19.6 | 50.7 | 29.3 | 99.6 |
| sla_compliant_goodput_rps | 19.6 | 50.7 | 29.3 | 99.6 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 7.8 | 7.9 | 8.0 | 7.9 |
| p95_ms | 16.8 | 17.6 | 15.8 | 17.0 |
| p99_ms | 26.2 | 27.0 | 23.8 | 25.9 |
| p999_ms | 42.3 | 91.4 | 94.1 | 93.3 |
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

DB states: {'COMPLETED': 2987}
