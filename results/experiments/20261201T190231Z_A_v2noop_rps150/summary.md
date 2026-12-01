# Run 20261201T190231Z_A_v2noop_rps150

- target: **v2**, backend_mode: **noop**, commit `4c146411a2` (DIRTY)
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
| p50_ms | 11.5 | 11.5 | 11.2 | 11.4 |
| p95_ms | 33.9 | 35.9 | 33.8 | 35.1 |
| p99_ms | 68.2 | 74.5 | 81.7 | 77.1 |
| p999_ms | 106.1 | 106.8 | 141.8 | 121.0 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 3.5 | 3.3 | 3.2 | 3.3 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 4471}
