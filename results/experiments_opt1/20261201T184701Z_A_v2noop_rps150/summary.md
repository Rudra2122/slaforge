# Run 20261201T184701Z_A_v2noop_rps150

- target: **v2**, backend_mode: **noop**, commit `0e3f556e51` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '30', 'standard': '75', 'batch': '45'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 29.4 | 74.9 | 44.7 | 149.0 |
| success_rps | 29.4 | 74.9 | 44.7 | 149.0 |
| sla_compliant_goodput_rps | 29.4 | 74.9 | 44.7 | 149.0 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 15.1 | 15.5 | 14.7 | 15.3 |
| p95_ms | 51.2 | 57.4 | 51.9 | 54.3 |
| p99_ms | 82.5 | 104.2 | 84.4 | 95.0 |
| p999_ms | 107.0 | 161.6 | 101.1 | 139.5 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 3.4 | 3.5 | 3.5 | 3.5 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 4471}
