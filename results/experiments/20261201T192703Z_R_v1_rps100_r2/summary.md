# Run 20261201T192703Z_R_v1_rps100_r2

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 2, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 19.6 | 50.7 | 29.3 | 99.6 |
| success_rps | 19.6 | 50.7 | 29.3 | 99.6 |
| sla_compliant_goodput_rps | 19.6 | 50.7 | 29.3 | 99.6 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 5.7 | 5.7 | 5.8 | 5.7 |
| p95_ms | 11.0 | 11.0 | 11.3 | 11.1 |
| p99_ms | 17.5 | 18.7 | 19.6 | 18.3 |
| p999_ms | 28.5 | 36.3 | 43.3 | 37.6 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.0 | 2.1 | 2.2 | 2.1 |

