# Run 20261201T192424Z_C_route_adaptive_quality_first

- target: **v2**, backend_mode: **simulated**, commit `5e663b2d92`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '60'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | ALL |
|---|---|---|---|
| offered_rps | 19.9 | 59.8 | 79.7 |
| success_rps | 19.9 | 56.9 | 76.8 |
| sla_compliant_goodput_rps | 19.9 | 56.9 | 76.8 |
| success_rate | 1.0000 | 0.9523 | 0.9642 |
| p50_ms | 31.3 | 1,004.3 | 737.8 |
| p95_ms | 49.8 | 1,894.3 | 1,877.8 |
| p99_ms | 59.1 | 1,944.3 | 1,938.8 |
| p999_ms | 81.4 | 1,991.6 | 1,981.4 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 0 | 114 | 114 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.7 | 2.4 | 2.6 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 8, 'EXPIRED': 106, 'COMPLETED': 3073}
