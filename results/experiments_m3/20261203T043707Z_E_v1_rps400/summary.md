# Run 20261203T043707Z_E_v1_rps400

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '80', 'standard': '200', 'batch': '120'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 4}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 78.4 | 199.2 | 119.2 | 396.9 |
| success_rps | 78.4 | 199.2 | 119.2 | 396.9 |
| sla_compliant_goodput_rps | 78.4 | 199.2 | 119.2 | 396.9 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 3.3 | 3.3 | 3.3 | 3.3 |
| p95_ms | 5.0 | 4.9 | 4.9 | 4.9 |
| p99_ms | 30.0 | 20.7 | 17.0 | 22.5 |
| p999_ms | 111.7 | 118.3 | 112.9 | 117.7 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.3 | 1.3 | 1.3 | 1.3 |

