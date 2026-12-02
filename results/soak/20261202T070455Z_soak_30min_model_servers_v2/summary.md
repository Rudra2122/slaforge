# Run 20261202T070455Z_soak_30min_model_servers_v2

- target: **v2**, backend_mode: **simulated**, commit `f13ba02fd1`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 1800.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 15.0 | 39.8 | 24.9 | 79.7 |
| success_rps | 15.0 | 39.8 | 24.9 | 79.7 |
| sla_compliant_goodput_rps | 15.0 | 39.8 | 24.9 | 79.7 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 35.1 | 53.6 | 87.7 | 56.7 |
| p95_ms | 56.7 | 89.6 | 150.6 | 124.7 |
| p99_ms | 73.7 | 114.4 | 186.5 | 163.3 |
| p999_ms | 140.4 | 192.9 | 263.0 | 229.9 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.3 | 2.3 | 2.3 | 2.3 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 143538}
