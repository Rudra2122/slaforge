# Run 20261202T060835Z_inc_db_pool_exhaustion

- target: **v2**, backend_mode: **simulated**, commit `b22be81cd1` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 21, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 14.7 | 39.6 | 25.4 | 79.7 |
| success_rps | 14.7 | 39.6 | 25.4 | 79.7 |
| sla_compliant_goodput_rps | 11.8 | 39.6 | 25.4 | 76.8 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 158.9 | 178.4 | 218.4 | 192.0 |
| p95_ms | 467.7 | 496.1 | 540.2 | 507.8 |
| p99_ms | 527.7 | 590.2 | 629.7 | 600.3 |
| p999_ms | 644.3 | 672.7 | 710.0 | 688.3 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.1 | 2.2 | 2.1 | 2.1 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2391}
