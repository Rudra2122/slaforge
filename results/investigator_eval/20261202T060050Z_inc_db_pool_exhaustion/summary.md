# Run 20261202T060050Z_inc_db_pool_exhaustion

- target: **v2**, backend_mode: **simulated**, commit `b22be81cd1` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 7, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 15.8 | 40.6 | 25.8 | 82.2 |
| success_rps | 15.7 | 40.6 | 25.8 | 82.1 |
| sla_compliant_goodput_rps | 13.6 | 40.6 | 25.8 | 80.0 |
| success_rate | 0.9937 | 1.0000 | 1.0000 | 0.9988 |
| p50_ms | 181.2 | 175.9 | 218.3 | 190.2 |
| p95_ms | 566.0 | 622.0 | 676.8 | 638.1 |
| p99_ms | 708.4 | 746.2 | 778.6 | 758.8 |
| p999_ms | 789.1 | 839.1 | 868.7 | 854.4 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 3 | 0 | 0 | 3 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.3 | 2.2 | 2.2 | 2.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 3, 'COMPLETED': 2463}
