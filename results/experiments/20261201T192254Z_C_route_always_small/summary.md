# Run 20261201T192254Z_C_route_always_small

- target: **v2**, backend_mode: **simulated**, commit `5e663b2d92`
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
| p50_ms | 31.5 | 48.5 | 43.3 |
| p95_ms | 50.5 | 81.2 | 77.9 |
| p99_ms | 61.1 | 96.4 | 94.6 |
| p999_ms | 77.0 | 116.9 | 116.0 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.2 | 2.1 | 2.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 3187}
