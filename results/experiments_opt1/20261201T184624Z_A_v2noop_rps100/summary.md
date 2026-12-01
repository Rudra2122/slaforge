# Run 20261201T184624Z_A_v2noop_rps100

- target: **v2**, backend_mode: **noop**, commit `0e3f556e51` (DIRTY)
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
| p50_ms | 11.1 | 11.1 | 11.4 | 11.2 |
| p95_ms | 27.0 | 28.3 | 27.7 | 28.0 |
| p99_ms | 51.5 | 48.7 | 66.1 | 54.8 |
| p999_ms | 84.3 | 80.8 | 80.3 | 84.5 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.9 | 2.6 | 2.5 | 2.8 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2972}
