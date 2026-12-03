# Run 20261203T030735Z_A_v1_rps100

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
| p50_ms | 9.1 | 9.3 | 9.4 | 9.3 |
| p95_ms | 19.1 | 18.6 | 19.1 | 18.9 |
| p99_ms | 48.3 | 59.7 | 41.6 | 57.3 |
| p999_ms | 396.8 | 409.4 | 384.7 | 397.1 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 4.8 | 6.9 | 6.1 | 5.9 |

