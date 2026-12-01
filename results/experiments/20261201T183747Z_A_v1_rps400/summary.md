# Run 20261201T183747Z_A_v1_rps400

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '80', 'standard': '200', 'batch': '120'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 25278.2 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 79.6 | 199.9 | 119.8 | 399.3 |
| success_rps | 79.6 | 199.8 | 119.7 | 399.1 |
| sla_compliant_goodput_rps | 1.6 | 12.7 | 119.7 | 134.0 |
| success_rate | 1.0000 | 0.9995 | 0.9994 | 0.9996 |
| p50_ms | 19,168.4 | 19,522.4 | 18,834.7 | 19,228.2 |
| p95_ms | 38,054.5 | 38,214.9 | 37,721.2 | 37,998.7 |
| p99_ms | 45,798.3 | 46,207.6 | 45,249.4 | 45,804.8 |
| p999_ms | 57,404.0 | 54,910.2 | 55,884.1 | 55,960.4 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 3 | 2 | 5 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 25,245.6 | 25,269.6 | 25,300.4 | 25,278.2 |

