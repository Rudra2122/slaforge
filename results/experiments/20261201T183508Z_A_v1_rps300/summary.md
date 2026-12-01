# Run 20261201T183508Z_A_v1_rps300

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '60', 'standard': '150', 'batch': '90'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 59.6 | 149.7 | 90.1 | 299.4 |
| success_rps | 59.6 | 149.7 | 90.1 | 299.4 |
| sla_compliant_goodput_rps | 59.6 | 149.7 | 90.1 | 299.4 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 9.9 | 9.8 | 9.8 | 9.8 |
| p95_ms | 42.7 | 38.7 | 38.5 | 39.0 |
| p99_ms | 114.0 | 85.1 | 85.9 | 91.9 |
| p999_ms | 152.4 | 199.4 | 184.4 | 193.5 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 8.1 | 8.6 | 8.2 | 8.3 |

