# Run 20261203T032902Z_D_v1_overload

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '100', 'standard': '250', 'batch': '150'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 28146.1 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 99.1 | 250.7 | 151.4 | 501.2 |
| success_rps | 99.1 | 250.7 | 151.4 | 501.2 |
| sla_compliant_goodput_rps | 1.5 | 14.7 | 151.4 | 167.5 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 18,639.0 | 18,365.3 | 18,531.3 | 18,442.1 |
| p95_ms | 37,518.2 | 36,758.8 | 37,280.4 | 37,104.9 |
| p99_ms | 43,585.3 | 43,446.9 | 43,932.5 | 43,734.4 |
| p999_ms | 54,648.4 | 52,806.8 | 54,470.1 | 53,848.8 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 28,126.7 | 28,073.6 | 28,180.6 | 28,146.1 |

