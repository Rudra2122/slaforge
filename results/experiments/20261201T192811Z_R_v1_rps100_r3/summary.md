# Run 20261201T192811Z_R_v1_rps100_r3

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 3, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 21.1 | 49.2 | 29.8 | 100.1 |
| success_rps | 21.1 | 49.2 | 29.8 | 100.1 |
| sla_compliant_goodput_rps | 21.1 | 49.2 | 29.8 | 100.1 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 5.5 | 5.4 | 5.4 | 5.4 |
| p95_ms | 10.3 | 10.5 | 9.9 | 10.4 |
| p99_ms | 16.1 | 17.0 | 14.2 | 15.7 |
| p999_ms | 72.0 | 62.1 | 55.8 | 66.0 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.1 | 2.1 | 2.2 | 2.2 |

