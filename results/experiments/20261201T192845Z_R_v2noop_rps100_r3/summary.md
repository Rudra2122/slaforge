# Run 20261201T192845Z_R_v2noop_rps100_r3

- target: **v2**, backend_mode: **noop**, commit `5e663b2d92`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 3, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 21.1 | 49.2 | 29.8 | 100.1 |
| success_rps | 21.1 | 49.2 | 29.8 | 100.1 |
| sla_compliant_goodput_rps | 21.1 | 49.2 | 29.8 | 100.1 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 7.7 | 7.6 | 7.5 | 7.6 |
| p95_ms | 15.0 | 15.3 | 15.7 | 15.4 |
| p99_ms | 29.0 | 22.1 | 25.3 | 25.0 |
| p999_ms | 51.7 | 62.8 | 54.9 | 62.4 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.0 | 2.2 | 2.1 | 2.1 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 3002}
