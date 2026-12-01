# Run 20261201T192952Z_R_v2noop_rps100_r4

- target: **v2**, backend_mode: **noop**, commit `5e663b2d92`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 4, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 18.2 | 50.7 | 31.8 | 100.6 |
| success_rps | 18.2 | 50.7 | 31.8 | 100.6 |
| sla_compliant_goodput_rps | 18.2 | 50.7 | 31.8 | 100.6 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 9.5 | 9.2 | 9.2 | 9.3 |
| p95_ms | 21.9 | 21.7 | 20.2 | 21.2 |
| p99_ms | 43.2 | 51.9 | 40.3 | 44.9 |
| p999_ms | 71.7 | 85.9 | 72.3 | 81.5 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.1 | 2.2 | 2.1 | 2.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 3019}
