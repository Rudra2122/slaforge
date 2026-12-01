# Run 20261201T191111Z_B3_fifo_rate_concurrency

- target: **v2**, backend_mode: **simulated**, commit `4c146411a2` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '15', 'batch': '140'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | batch | ALL |
|---|---|---|---|
| offered_rps | 15.0 | 139.4 | 154.4 |
| success_rps | 15.0 | 38.4 | 53.4 |
| sla_compliant_goodput_rps | 15.0 | 38.4 | 53.4 |
| success_rate | 1.0000 | 0.2755 | 0.3458 |
| p50_ms | 47.6 | 92.9 | 82.6 |
| p95_ms | 108.2 | 164.6 | 158.1 |
| p99_ms | 132.0 | 206.9 | 199.7 |
| p999_ms | 145.0 | 256.5 | 249.2 |
| admission_rejections | 0 | 4,041 | 4,041 |
| server_errors_5xx | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.2 | 2.2 | 2.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2136}
