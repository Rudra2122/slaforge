# Run 20261203T052216Z_inc_db_slowdown

- target: **v2**, backend_mode: **simulated**, commit `13d98d62b1`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 41, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 14.2 | 40.3 | 25.2 | 79.7 |
| success_rps | 14.2 | 40.3 | 25.2 | 79.7 |
| sla_compliant_goodput_rps | 14.2 | 40.3 | 25.2 | 79.7 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 68.6 | 84.2 | 116.4 | 88.1 |
| p95_ms | 90.6 | 118.3 | 175.4 | 147.3 |
| p99_ms | 106.2 | 136.7 | 201.4 | 184.2 |
| p999_ms | 116.0 | 154.9 | 240.3 | 220.5 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 4.0 | 3.4 | 3.4 | 3.4 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2390}
