# Run 20261203T032116Z_B1_fifo_noprotection

- target: **v2**, backend_mode: **simulated**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'batch': '140'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 21180.9 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | batch | ALL |
|---|---|---|---|
| offered_rps | 15.0 | 139.4 | 154.4 |
| success_rps | 4.5 | 114.8 | 119.3 |
| sla_compliant_goodput_rps | 1.1 | 114.8 | 115.9 |
| success_rate | 0.3038 | 0.8229 | 0.7725 |
| p50_ms | 18,720.3 | 18,107.2 | 18,172.8 |
| p95_ms | 63,112.2 | 65,192.5 | 65,138.8 |
| p99_ms | 71,925.0 | 76,261.2 | 76,144.7 |
| p999_ms | 75,976.7 | 83,725.2 | 83,701.8 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 337 | 160 | 497 |
| connection_errors | 80 | 828 | 908 |
| dispatch_lag_p99_ms | 20,969.8 | 21,247.6 | 21,180.9 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 8, 'EXPIRED': 316, 'COMPLETED': 4772, 'REJECTED': 173}
