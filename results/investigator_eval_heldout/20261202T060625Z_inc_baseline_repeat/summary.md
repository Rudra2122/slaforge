# Run 20261202T060625Z_inc_baseline_repeat

- target: **v2**, backend_mode: **simulated**, commit `b22be81cd1` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 22, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 16.1 | 39.5 | 25.1 | 80.7 |
| success_rps | 16.1 | 39.5 | 25.1 | 80.7 |
| sla_compliant_goodput_rps | 16.1 | 39.5 | 25.1 | 80.7 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 30.3 | 47.1 | 79.6 | 49.1 |
| p95_ms | 49.7 | 76.2 | 134.8 | 110.2 |
| p99_ms | 61.7 | 93.5 | 172.7 | 141.4 |
| p999_ms | 76.4 | 108.6 | 194.6 | 190.6 |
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

DB states: {'COMPLETED': 2421}
