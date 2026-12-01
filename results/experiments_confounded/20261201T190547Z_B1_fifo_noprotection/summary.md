# Run 20261201T190547Z_B1_fifo_noprotection

- target: **v2**, backend_mode: **simulated**, commit `4c146411a2` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'batch': '250'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 63006.3 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | batch | ALL |
|---|---|---|---|
| offered_rps | 19.9 | 249.8 | 269.8 |
| success_rps | 14.7 | 249.8 | 264.5 |
| sla_compliant_goodput_rps | 0.6 | 249.8 | 250.4 |
| success_rate | 0.7365 | 1.0000 | 0.9805 |
| p50_ms | 39,579.6 | 34,849.7 | 35,130.9 |
| p95_ms | 87,610.4 | 88,777.5 | 88,701.1 |
| p99_ms | 95,094.6 | 99,898.6 | 99,868.7 |
| p999_ms | 103,170.6 | 110,429.2 | 110,393.2 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 210 | 0 | 210 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 62,239.4 | 63,012.8 | 63,006.3 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 74, 'COMPLETED': 10580}
