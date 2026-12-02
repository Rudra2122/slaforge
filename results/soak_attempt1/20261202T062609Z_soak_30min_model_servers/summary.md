# Run 20261202T062609Z_soak_30min_model_servers

- target: **v2**, backend_mode: **simulated**, commit `bef7828cf7`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '25'}, 'duration_s': 1800.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 213150.2 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 15.0 | 39.8 | 24.9 | 79.7 |
| success_rps | 12.7 | 38.1 | 24.1 | 74.9 |
| sla_compliant_goodput_rps | 0.1 | 0.7 | 24.1 | 24.9 |
| success_rate | 0.8517 | 0.9569 | 0.9645 | 0.9395 |
| p50_ms | 117,049.6 | 119,649.2 | 118,235.9 | 118,719.1 |
| p95_ms | 244,335.5 | 245,865.4 | 246,287.2 | 245,742.8 |
| p99_ms | 286,187.6 | 288,449.0 | 286,949.2 | 287,579.8 |
| p999_ms | 345,627.3 | 343,880.7 | 341,253.4 | 343,290.6 |
| admission_rejections | 928 | 2,635 | 1,580 | 5,143 |
| server_errors_5xx | 3,067 | 457 | 13 | 3,537 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 213,024.3 | 213,209.6 | 213,139.4 | 213,150.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 134858, 'EXPIRED': 3469, 'REJECTED': 7, 'TIMED_OUT': 46}
