# Run 20261202T055839Z_inc_baseline_repeat

- target: **v2**, backend_mode: **simulated**, commit `b22be81cd1` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 14.9 | 39.0 | 25.6 | 79.5 |
| success_rps | 14.9 | 39.0 | 25.6 | 79.5 |
| sla_compliant_goodput_rps | 14.9 | 39.0 | 25.6 | 79.5 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 29.7 | 45.7 | 77.9 | 49.1 |
| p95_ms | 47.1 | 75.9 | 139.2 | 113.5 |
| p99_ms | 57.0 | 92.6 | 176.5 | 149.2 |
| p999_ms | 66.3 | 108.3 | 217.1 | 203.8 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.0 | 2.1 | 2.1 | 2.1 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2386}
