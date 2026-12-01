# Run 20261201T190340Z_A_v2noop_rps250

- target: **v2**, backend_mode: **noop**, commit `4c146411a2` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '50', 'standard': '125', 'batch': '75'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 18450.2 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 48.8 | 124.9 | 75.0 | 248.7 |
| success_rps | 43.4 | 119.0 | 71.3 | 233.7 |
| sla_compliant_goodput_rps | 2.9 | 15.1 | 71.3 | 89.4 |
| success_rate | 0.8887 | 0.9530 | 0.9507 | 0.9397 |
| p50_ms | 14,586.0 | 14,713.9 | 15,324.3 | 14,836.7 |
| p95_ms | 41,847.3 | 42,231.9 | 43,603.5 | 42,415.3 |
| p99_ms | 51,527.3 | 53,274.6 | 54,833.4 | 53,663.2 |
| p999_ms | 62,044.0 | 62,099.9 | 61,606.3 | 62,049.3 |
| admission_rejections | 95 | 176 | 111 | 382 |
| server_errors_5xx | 68 | 0 | 0 | 68 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 18,452.0 | 18,445.4 | 18,454.8 | 18,450.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 68, 'COMPLETED': 7012}
