# Run 20261203T032522Z_B4_tiered_full

- target: **v2**, backend_mode: **simulated**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'batch': '140'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | batch | ALL |
|---|---|---|---|
| offered_rps | 15.0 | 139.4 | 154.4 |
| success_rps | 15.0 | 32.1 | 47.0 |
| sla_compliant_goodput_rps | 15.0 | 32.1 | 47.1 |
| success_rate | 1.0000 | 0.2300 | 0.3047 |
| p50_ms | 33.4 | 111.8 | 83.5 |
| p95_ms | 52.4 | 222.6 | 206.5 |
| p99_ms | 71.8 | 286.1 | 268.3 |
| p999_ms | 102.6 | 342.1 | 332.4 |
| admission_rejections | 0 | 4,295 | 4,295 |
| server_errors_5xx | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 5.4 | 4.2 | 4.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 1882}
