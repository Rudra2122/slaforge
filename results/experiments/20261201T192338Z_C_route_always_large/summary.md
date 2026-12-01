# Run 20261201T192338Z_C_route_always_large

- target: **v2**, backend_mode: **simulated**, commit `5e663b2d92`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '60'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | ALL |
|---|---|---|---|
| offered_rps | 19.9 | 59.8 | 79.7 |
| success_rps | 18.0 | 39.0 | 57.0 |
| sla_compliant_goodput_rps | 18.0 | 38.9 | 56.9 |
| success_rate | 0.9034 | 0.6536 | 0.7160 |
| p50_ms | 68.7 | 1,800.1 | 1,159.2 |
| p95_ms | 121.0 | 1,958.7 | 1,947.4 |
| p99_ms | 153.8 | 1,987.0 | 1,982.4 |
| p999_ms | 218.0 | 2,011.5 | 2,006.6 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 77 | 828 | 905 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 4.0 | 4.4 | 4.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 23, 'EXPIRED': 488, 'COMPLETED': 2282, 'REJECTED': 394}
