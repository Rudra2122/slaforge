# Run 20261201T193307Z_D_v2noop_overload

- target: **v2**, backend_mode: **noop**, commit `5e663b2d92`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '100', 'standard': '250', 'batch': '150'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 60082.9 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 99.1 | 250.7 | 151.4 | 501.2 |
| success_rps | 98.5 | 250.7 | 151.4 | 500.6 |
| sla_compliant_goodput_rps | 0.3 | 3.1 | 151.4 | 154.8 |
| success_rate | 0.9943 | 1.0000 | 1.0000 | 0.9989 |
| p50_ms | 43,813.1 | 44,040.9 | 43,722.5 | 43,898.5 |
| p95_ms | 75,637.0 | 76,593.2 | 77,829.7 | 76,714.7 |
| p99_ms | 84,149.7 | 84,414.6 | 84,752.8 | 84,434.3 |
| p999_ms | 95,327.0 | 92,513.6 | 94,278.8 | 94,256.4 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 17 | 0 | 0 | 17 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 60,004.6 | 59,561.6 | 60,865.9 | 60,082.9 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 17, 'COMPLETED': 15019}
