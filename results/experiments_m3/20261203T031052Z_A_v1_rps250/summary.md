# Run 20261203T031052Z_A_v1_rps250

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '50', 'standard': '125', 'batch': '75'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 48.8 | 124.9 | 75.0 | 248.7 |
| success_rps | 48.8 | 124.9 | 75.0 | 248.7 |
| sla_compliant_goodput_rps | 48.8 | 124.9 | 75.0 | 248.7 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 4.0 | 4.0 | 4.0 | 4.0 |
| p95_ms | 6.2 | 6.2 | 6.0 | 6.1 |
| p99_ms | 10.1 | 11.9 | 8.1 | 10.0 |
| p999_ms | 79.0 | 115.8 | 94.4 | 113.3 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.4 | 1.5 | 1.4 | 1.5 |

