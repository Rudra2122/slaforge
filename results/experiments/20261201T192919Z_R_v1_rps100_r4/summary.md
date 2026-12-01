# Run 20261201T192919Z_R_v1_rps100_r4

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 4, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 18.2 | 50.7 | 31.8 | 100.6 |
| success_rps | 18.2 | 50.7 | 31.8 | 100.6 |
| sla_compliant_goodput_rps | 18.2 | 50.7 | 31.8 | 100.6 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 5.5 | 5.4 | 5.6 | 5.5 |
| p95_ms | 10.1 | 10.1 | 9.7 | 9.9 |
| p99_ms | 24.6 | 14.0 | 13.1 | 14.4 |
| p999_ms | 61.7 | 34.9 | 23.2 | 36.5 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.1 | 2.1 | 2.1 | 2.1 |

