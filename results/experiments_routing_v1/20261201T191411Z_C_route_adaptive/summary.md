# Run 20261201T191411Z_C_route_adaptive

- target: **v2**, backend_mode: **simulated**, commit `4c146411a2` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '60'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | ALL |
|---|---|---|---|
| offered_rps | 19.9 | 59.8 | 79.7 |
| success_rps | 19.9 | 57.9 | 77.8 |
| sla_compliant_goodput_rps | 19.9 | 57.8 | 77.8 |
| success_rate | 1.0000 | 0.9686 | 0.9765 |
| p50_ms | 30.8 | 1,253.7 | 891.9 |
| p95_ms | 50.6 | 1,878.7 | 1,859.4 |
| p99_ms | 58.6 | 1,941.6 | 1,932.6 |
| p999_ms | 101.9 | 1,996.6 | 1,993.3 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 0 | 75 | 75 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.5 | 2.5 | 2.5 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 1, 'EXPIRED': 74, 'COMPLETED': 3112}
