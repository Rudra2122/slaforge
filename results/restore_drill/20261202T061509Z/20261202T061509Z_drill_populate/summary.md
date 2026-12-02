# Run 20261202T061509Z_drill_populate

- target: **v2**, backend_mode: **simulated**, commit `b22be81cd1` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '40', 'batch': '20'}, 'duration_s': 20.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 20.5 | 38.5 | 19.4 | 78.5 |
| success_rps | 20.5 | 38.5 | 19.4 | 78.5 |
| sla_compliant_goodput_rps | 20.5 | 38.5 | 19.4 | 78.5 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 32.5 | 48.5 | 81.5 | 48.5 |
| p95_ms | 53.7 | 79.6 | 136.7 | 111.2 |
| p99_ms | 66.0 | 94.6 | 159.4 | 138.6 |
| p999_ms | 73.2 | 115.5 | 190.4 | 173.4 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.3 | 2.2 | 2.2 | 2.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 1569}
