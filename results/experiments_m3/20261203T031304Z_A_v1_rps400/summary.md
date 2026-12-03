# Run 20261203T031304Z_A_v1_rps400

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '80', 'standard': '200', 'batch': '120'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 79.6 | 199.9 | 119.8 | 399.3 |
| success_rps | 79.6 | 199.9 | 119.8 | 399.3 |
| sla_compliant_goodput_rps | 79.6 | 199.9 | 119.8 | 399.3 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 3.1 | 3.1 | 3.1 | 3.1 |
| p95_ms | 6.4 | 6.4 | 6.4 | 6.4 |
| p99_ms | 16.7 | 17.8 | 15.5 | 16.8 |
| p999_ms | 72.2 | 111.2 | 80.8 | 89.9 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.1 | 2.1 | 2.0 | 2.1 |

