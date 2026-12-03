# Run 20261203T031547Z_R_v1_rps100_r1

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 20.0 | 49.9 | 29.2 | 99.1 |
| success_rps | 20.0 | 49.9 | 29.2 | 99.1 |
| sla_compliant_goodput_rps | 20.0 | 49.9 | 29.2 | 99.1 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 6.1 | 5.9 | 5.9 | 5.9 |
| p95_ms | 11.8 | 12.1 | 12.7 | 12.3 |
| p99_ms | 14.7 | 15.3 | 16.0 | 15.3 |
| p999_ms | 43.7 | 31.7 | 31.4 | 41.8 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.0 | 1.7 | 1.9 | 1.9 |

