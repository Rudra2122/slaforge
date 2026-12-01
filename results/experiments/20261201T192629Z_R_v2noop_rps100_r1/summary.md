# Run 20261201T192629Z_R_v2noop_rps100_r1

- target: **v2**, backend_mode: **noop**, commit `5e663b2d92`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 20.0 | 49.9 | 29.2 | 99.1 |
| success_rps | 20.0 | 49.9 | 29.2 | 99.1 |
| sla_compliant_goodput_rps | 20.0 | 49.9 | 29.2 | 99.1 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 8.4 | 8.4 | 8.6 | 8.4 |
| p95_ms | 16.0 | 17.2 | 18.0 | 17.2 |
| p99_ms | 26.3 | 21.7 | 22.1 | 22.0 |
| p999_ms | 40.8 | 39.0 | 28.9 | 37.4 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.0 | 2.1 | 2.1 | 2.1 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2972}
