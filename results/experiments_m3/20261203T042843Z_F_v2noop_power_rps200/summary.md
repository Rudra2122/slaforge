# Run 20261203T042843Z_F_v2noop_power_rps200

- target: **v2**, backend_mode: **noop**, commit `5c4dbb607c`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '40', 'standard': '100', 'batch': '60'}, 'duration_s': 60.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 39.8 | 100.0 | 59.9 | 199.7 |
| success_rps | 39.8 | 100.0 | 59.9 | 199.7 |
| sla_compliant_goodput_rps | 39.8 | 100.0 | 59.9 | 199.7 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 5.5 | 5.6 | 5.5 | 5.5 |
| p95_ms | 7.9 | 7.9 | 7.8 | 7.9 |
| p99_ms | 11.3 | 10.7 | 10.3 | 10.9 |
| p999_ms | 71.5 | 106.9 | 81.5 | 82.3 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.2 | 1.3 | 1.3 | 1.3 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 11979}
