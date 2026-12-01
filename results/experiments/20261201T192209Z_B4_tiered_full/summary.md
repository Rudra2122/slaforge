# Run 20261201T192209Z_B4_tiered_full

- target: **v2**, backend_mode: **simulated**, commit `5e663b2d92`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '15', 'batch': '140'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | batch | ALL |
|---|---|---|---|
| offered_rps | 15.0 | 139.4 | 154.4 |
| success_rps | 15.0 | 37.8 | 52.8 |
| sla_compliant_goodput_rps | 15.0 | 37.8 | 52.8 |
| success_rate | 1.0000 | 0.2711 | 0.3418 |
| p50_ms | 32.2 | 92.0 | 74.8 |
| p95_ms | 49.9 | 184.1 | 172.5 |
| p99_ms | 67.1 | 230.1 | 217.1 |
| p999_ms | 96.9 | 287.1 | 283.7 |
| admission_rejections | 0 | 4,066 | 4,066 |
| server_errors_5xx | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.2 | 2.5 | 2.4 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 2111}
