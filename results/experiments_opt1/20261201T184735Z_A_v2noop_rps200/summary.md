# Run 20261201T184735Z_A_v2noop_rps200

- target: **v2**, backend_mode: **noop**, commit `0e3f556e51` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '40', 'standard': '100', 'batch': '60'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 9135.2 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 39.3 | 99.1 | 60.7 | 199.1 |
| success_rps | 31.6 | 88.1 | 54.2 | 173.9 |
| sla_compliant_goodput_rps | 8.2 | 25.8 | 54.2 | 88.1 |
| success_rate | 0.8048 | 0.8890 | 0.8919 | 0.8733 |
| p50_ms | 9,518.6 | 11,724.4 | 10,809.4 | 11,095.2 |
| p95_ms | 26,801.4 | 27,949.9 | 27,614.2 | 27,773.4 |
| p99_ms | 30,497.6 | 34,186.5 | 33,472.0 | 33,689.7 |
| p999_ms | 35,573.1 | 38,856.8 | 36,302.4 | 38,280.6 |
| admission_rejections | 132 | 319 | 194 | 645 |
| server_errors_5xx | 98 | 11 | 3 | 112 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 9,138.6 | 9,132.1 | 9,133.6 | 9,135.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 5216, 'EXPIRED': 100}
