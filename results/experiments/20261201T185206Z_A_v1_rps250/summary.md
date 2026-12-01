# Run 20261201T185206Z_A_v1_rps250

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '50', 'standard': '125', 'batch': '75'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 48.8 | 124.9 | 75.0 | 248.7 |
| success_rps | 48.8 | 124.9 | 75.0 | 248.7 |
| sla_compliant_goodput_rps | 48.8 | 124.9 | 75.0 | 248.7 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 7.9 | 7.9 | 7.8 | 7.9 |
| p95_ms | 26.1 | 26.5 | 24.4 | 25.5 |
| p99_ms | 49.0 | 51.5 | 45.5 | 49.8 |
| p999_ms | 124.5 | 126.1 | 118.3 | 124.9 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 3.4 | 3.8 | 4.0 | 3.8 |

