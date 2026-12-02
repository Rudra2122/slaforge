# Run 20261202T055756Z_inc_baseline

- target: **v2**, backend_mode: **simulated**, commit `b22be81cd1` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 7, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 15.8 | 40.6 | 25.8 | 82.2 |
| success_rps | 15.8 | 40.6 | 25.8 | 82.2 |
| sla_compliant_goodput_rps | 15.8 | 40.6 | 25.8 | 82.2 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 30.0 | 45.4 | 78.0 | 47.8 |
| p95_ms | 50.2 | 76.6 | 136.1 | 112.5 |
| p99_ms | 56.8 | 94.7 | 165.1 | 143.3 |
| p999_ms | 69.6 | 111.1 | 198.3 | 175.8 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.1 | 2.1 | 2.1 | 2.1 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2466}
