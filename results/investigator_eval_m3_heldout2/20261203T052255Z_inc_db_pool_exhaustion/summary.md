# Run 20261203T052255Z_inc_db_pool_exhaustion

- target: **v2**, backend_mode: **simulated**, commit `13d98d62b1`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 30.0, 'seed': 41, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 14.2 | 40.3 | 25.2 | 79.7 |
| success_rps | 5.7 | 38.9 | 25.1 | 69.7 |
| sla_compliant_goodput_rps | 5.1 | 28.9 | 25.1 | 59.1 |
| success_rate | 0.4047 | 0.9653 | 0.9947 | 0.8749 |
| p50_ms | 258.3 | 1,042.2 | 1,131.5 | 1,004.1 |
| p95_ms | 438.2 | 3,367.3 | 3,692.8 | 3,532.1 |
| p99_ms | 719.1 | 3,825.9 | 3,863.6 | 3,840.4 |
| p999_ms | 742.7 | 3,889.2 | 3,973.7 | 3,968.6 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 253 | 42 | 4 | 299 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 5.3 | 5.0 | 4.4 | 5.0 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 291, 'COMPLETED': 2091}
