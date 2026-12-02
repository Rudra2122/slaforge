# Run 20261202T061423Z_crash_drill_inflight

- target: **v2**, backend_mode: **simulated**, commit `b22be81cd1` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'standard': '40'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | standard | ALL |
|---|---|---|
| offered_rps | 39.3 | 39.3 |
| success_rps | 39.2 | 39.2 |
| sla_compliant_goodput_rps | 39.2 | 39.2 |
| success_rate | 0.9983 | 0.9983 |
| p50_ms | 355.6 | 355.6 |
| p95_ms | 659.6 | 659.6 |
| p99_ms | 796.4 | 796.4 |
| p999_ms | 967.2 | 967.2 |
| admission_rejections | 0 | 0 |
| server_errors_5xx | 0 | 0 |
| connection_errors | 2 | 2 |
| dispatch_lag_p99_ms | 2.1 | 2.1 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 2, 'COMPLETED': 1176}
