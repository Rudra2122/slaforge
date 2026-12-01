# Run 20261201T185132Z_A_v1_rps150

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '30', 'standard': '75', 'batch': '45'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 29.4 | 74.9 | 44.7 | 149.0 |
| success_rps | 29.4 | 74.9 | 44.7 | 149.0 |
| sla_compliant_goodput_rps | 29.4 | 74.9 | 44.7 | 149.0 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 5.7 | 5.9 | 5.7 | 5.8 |
| p95_ms | 13.8 | 13.2 | 13.5 | 13.4 |
| p99_ms | 19.3 | 20.8 | 21.4 | 20.5 |
| p999_ms | 34.8 | 79.4 | 53.2 | 76.2 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.1 | 2.7 | 2.1 | 2.3 |

