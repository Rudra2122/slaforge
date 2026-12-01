# Run 20261201T193100Z_R_v2noop_rps100_r5

- target: **v2**, backend_mode: **noop**, commit `5e663b2d92`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 5, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 20.6 | 51.3 | 29.6 | 101.5 |
| success_rps | 20.6 | 51.3 | 29.6 | 101.5 |
| sla_compliant_goodput_rps | 20.6 | 51.3 | 29.6 | 101.5 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 8.9 | 9.1 | 8.8 | 8.9 |
| p95_ms | 18.5 | 19.8 | 19.7 | 19.6 |
| p99_ms | 27.7 | 25.6 | 26.4 | 26.5 |
| p999_ms | 34.0 | 43.4 | 52.8 | 51.8 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.1 | 2.1 | 2.2 | 2.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 3046}
