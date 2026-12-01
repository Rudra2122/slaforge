# Run 20261201T191240Z_C_route_always_small

- target: **v2**, backend_mode: **simulated**, commit `4c146411a2` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '60'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | ALL |
|---|---|---|---|
| offered_rps | 19.9 | 59.8 | 79.7 |
| success_rps | 19.9 | 59.8 | 79.7 |
| sla_compliant_goodput_rps | 19.9 | 59.8 | 79.7 |
| success_rate | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 31.5 | 48.1 | 43.9 |
| p95_ms | 50.4 | 80.8 | 77.6 |
| p99_ms | 63.2 | 95.9 | 93.0 |
| p999_ms | 76.3 | 113.1 | 112.4 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.2 | 2.2 | 2.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 3187}
