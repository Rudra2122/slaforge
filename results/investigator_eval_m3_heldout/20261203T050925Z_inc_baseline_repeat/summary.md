# Run 20261203T050925Z_inc_baseline_repeat

- target: **v2**, backend_mode: **simulated**, commit `972fcedbe7`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 5, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 14.6 | 42.6 | 23.8 | 81.0 |
| success_rps | 14.6 | 42.6 | 23.8 | 81.0 |
| sla_compliant_goodput_rps | 14.6 | 42.6 | 23.8 | 81.0 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 34.9 | 51.1 | 85.0 | 54.0 |
| p95_ms | 55.1 | 84.0 | 148.5 | 118.6 |
| p99_ms | 66.5 | 104.5 | 177.3 | 155.4 |
| p999_ms | 110.5 | 122.2 | 193.8 | 186.3 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 6.5 | 5.7 | 8.8 | 6.7 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2429}
