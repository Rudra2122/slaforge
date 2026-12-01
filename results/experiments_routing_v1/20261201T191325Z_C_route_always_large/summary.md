# Run 20261201T191325Z_C_route_always_large

- target: **v2**, backend_mode: **simulated**, commit `4c146411a2` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '60'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | ALL |
|---|---|---|---|
| offered_rps | 19.9 | 59.8 | 79.7 |
| success_rps | 0.0 | 45.3 | 45.3 |
| sla_compliant_goodput_rps | 0.0 | 45.1 | 45.1 |
| success_rate | 0.0000 | 0.7586 | 0.5689 |
| p50_ms | — | 1,763.6 | 1,763.6 |
| p95_ms | — | 1,956.1 | 1,956.1 |
| p99_ms | — | 1,986.6 | 1,986.6 |
| p999_ms | — | 2,011.8 | 2,011.8 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 797 | 577 | 1,374 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.9 | 3.5 | 3.4 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 8, 'EXPIRED': 1366, 'COMPLETED': 1813}
