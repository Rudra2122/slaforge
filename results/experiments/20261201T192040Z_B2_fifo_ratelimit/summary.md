# Run 20261201T192040Z_B2_fifo_ratelimit

- target: **v2**, backend_mode: **simulated**, commit `5e663b2d92`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '15', 'batch': '140'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | batch | ALL |
|---|---|---|---|
| offered_rps | 15.0 | 139.4 | 154.4 |
| success_rps | 14.1 | 92.1 | 106.2 |
| sla_compliant_goodput_rps | 14.0 | 92.1 | 106.2 |
| success_rate | 0.9416 | 0.6606 | 0.6879 |
| p50_ms | 70.2 | 126.2 | 120.1 |
| p95_ms | 270.7 | 531.7 | 498.0 |
| p99_ms | 385.5 | 737.1 | 722.5 |
| p999_ms | 412.0 | 867.8 | 863.9 |
| admission_rejections | 0 | 1,893 | 1,893 |
| server_errors_5xx | 35 | 0 | 35 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 7.9 | 6.8 | 7.0 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 3, 'EXPIRED': 32, 'COMPLETED': 4249}
