# Run 20261201T191156Z_B4_tiered_full

- target: **v2**, backend_mode: **simulated**, commit `4c146411a2` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '15', 'batch': '140'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | batch | ALL |
|---|---|---|---|
| offered_rps | 15.0 | 139.4 | 154.4 |
| success_rps | 15.0 | 15.5 | 30.5 |
| sla_compliant_goodput_rps | 15.0 | 15.5 | 30.5 |
| success_rate | 1.0000 | 0.1113 | 0.1975 |
| p50_ms | 30.0 | 262.9 | 66.7 |
| p95_ms | 51.3 | 386.8 | 351.6 |
| p99_ms | 62.6 | 447.5 | 417.5 |
| p999_ms | 88.3 | 494.0 | 487.7 |
| admission_rejections | 0 | 4,957 | 4,957 |
| server_errors_5xx | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.9 | 2.3 | 2.4 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 1220}
