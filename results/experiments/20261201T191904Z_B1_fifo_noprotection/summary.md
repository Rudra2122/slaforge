# Run 20261201T191904Z_B1_fifo_noprotection

- target: **v2**, backend_mode: **simulated**, commit `5e663b2d92`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '15', 'batch': '140'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 20850.8 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | batch | ALL |
|---|---|---|---|
| offered_rps | 15.0 | 139.4 | 154.4 |
| success_rps | 4.7 | 135.7 | 140.4 |
| sla_compliant_goodput_rps | 0.4 | 135.7 | 136.1 |
| success_rate | 0.3139 | 0.9733 | 0.9093 |
| p50_ms | 28,192.2 | 22,381.6 | 22,531.3 |
| p95_ms | 59,728.7 | 59,603.1 | 59,610.2 |
| p99_ms | 71,450.8 | 69,254.9 | 69,335.6 |
| p999_ms | 76,474.1 | 76,298.6 | 76,484.4 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 411 | 149 | 560 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 20,804.7 | 20,853.8 | 20,850.8 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 390, 'COMPLETED': 5617}
