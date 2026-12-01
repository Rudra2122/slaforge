# Run 20261201T193134Z_D_v1_overload

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '100', 'standard': '250', 'batch': '150'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 45577.6 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 99.1 | 250.7 | 151.4 | 501.2 |
| success_rps | 98.6 | 249.0 | 150.7 | 498.2 |
| sla_compliant_goodput_rps | 0.9 | 6.3 | 150.7 | 157.9 |
| success_rate | 0.9950 | 0.9930 | 0.9952 | 0.9940 |
| p50_ms | 34,635.3 | 33,945.5 | 33,560.4 | 33,943.2 |
| p95_ms | 58,132.8 | 58,671.1 | 59,188.0 | 58,722.7 |
| p99_ms | 65,055.1 | 65,738.5 | 65,483.0 | 65,500.0 |
| p999_ms | 73,780.7 | 74,370.8 | 74,153.8 | 74,421.9 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 14 | 50 | 20 | 84 |
| connection_errors | 1 | 3 | 2 | 6 |
| dispatch_lag_p99_ms | 45,565.7 | 45,519.5 | 45,594.5 | 45,577.6 |

