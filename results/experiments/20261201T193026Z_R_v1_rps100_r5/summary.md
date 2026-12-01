# Run 20261201T193026Z_R_v1_rps100_r5

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 5, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 20.6 | 51.3 | 29.6 | 101.5 |
| success_rps | 20.6 | 51.3 | 29.6 | 101.5 |
| sla_compliant_goodput_rps | 20.6 | 51.3 | 29.6 | 101.5 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 5.7 | 5.6 | 5.7 | 5.6 |
| p95_ms | 10.7 | 11.0 | 11.2 | 11.0 |
| p99_ms | 15.0 | 16.8 | 20.8 | 16.7 |
| p999_ms | 44.2 | 38.5 | 69.8 | 68.6 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.1 | 2.1 | 2.1 | 2.1 |

