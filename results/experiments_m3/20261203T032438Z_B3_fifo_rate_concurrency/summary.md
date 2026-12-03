# Run 20261203T032438Z_B3_fifo_rate_concurrency

- target: **v2**, backend_mode: **simulated**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'batch': '140'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | batch | ALL |
|---|---|---|---|
| offered_rps | 15.0 | 139.4 | 154.4 |
| success_rps | 15.0 | 39.0 | 54.0 |
| sla_compliant_goodput_rps | 15.0 | 39.0 | 54.0 |
| success_rate | 1.0000 | 0.2800 | 0.3498 |
| p50_ms | 48.8 | 94.1 | 83.3 |
| p95_ms | 106.9 | 165.0 | 157.8 |
| p99_ms | 130.2 | 196.6 | 190.4 |
| p999_ms | 161.7 | 238.2 | 234.6 |
| admission_rejections | 0 | 4,016 | 4,016 |
| server_errors_5xx | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 4.0 | 3.2 | 3.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2161}
