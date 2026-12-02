# Run 20261202T061236Z_crash_drill_sigkill_worker

- target: **v2**, backend_mode: **simulated**, commit `b22be81cd1` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '40'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | ALL |
|---|---|---|---|
| offered_rps | 20.0 | 39.6 | 59.6 |
| success_rps | 20.0 | 39.6 | 59.6 |
| sla_compliant_goodput_rps | 20.0 | 39.6 | 59.6 |
| success_rate | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 30.4 | 46.6 | 40.5 |
| p95_ms | 48.8 | 76.6 | 72.8 |
| p99_ms | 57.5 | 89.8 | 87.6 |
| p999_ms | 72.2 | 106.3 | 104.5 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.1 | 2.1 | 2.1 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 1787}
