# Run 20261201T192125Z_B3_fifo_rate_concurrency

- target: **v2**, backend_mode: **simulated**, commit `5e663b2d92`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '15', 'batch': '140'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | batch | ALL |
|---|---|---|---|
| offered_rps | 15.0 | 139.4 | 154.4 |
| success_rps | 15.0 | 41.5 | 56.5 |
| sla_compliant_goodput_rps | 15.0 | 41.5 | 56.5 |
| success_rate | 1.0000 | 0.2978 | 0.3659 |
| p50_ms | 34.4 | 87.2 | 73.8 |
| p95_ms | 79.9 | 151.5 | 144.8 |
| p99_ms | 108.6 | 190.7 | 183.5 |
| p999_ms | 134.5 | 242.6 | 234.0 |
| admission_rejections | 0 | 3,917 | 3,917 |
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

DB states: {'COMPLETED': 2260}
