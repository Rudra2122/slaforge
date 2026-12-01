# Run 20261201T183542Z_A_v2noop_rps300

- target: **v2**, backend_mode: **noop**, commit `fa286df85a` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '60', 'standard': '150', 'batch': '90'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 64339.6 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 59.6 | 149.7 | 90.1 | 299.4 |
| success_rps | 45.5 | 142.6 | 85.7 | 273.8 |
| sla_compliant_goodput_rps | 0.6 | 5.4 | 85.7 | 91.7 |
| success_rate | 0.7634 | 0.9528 | 0.9512 | 0.9146 |
| p50_ms | 50,797.6 | 48,420.4 | 46,028.0 | 48,237.7 |
| p95_ms | 91,071.3 | 93,042.3 | 92,219.9 | 92,598.7 |
| p99_ms | 102,264.0 | 104,244.7 | 103,782.3 | 103,826.3 |
| p999_ms | 115,658.3 | 116,609.7 | 114,013.1 | 115,895.2 |
| admission_rejections | 98 | 212 | 131 | 441 |
| server_errors_5xx | 325 | 0 | 1 | 326 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 64,426.4 | 64,341.2 | 64,245.1 | 64,339.6 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 325, 'COMPLETED': 8214}
