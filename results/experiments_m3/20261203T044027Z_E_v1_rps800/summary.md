# Run 20261203T044027Z_E_v1_rps800

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '160', 'standard': '400', 'batch': '240'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 4}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 158.0 | 403.4 | 243.8 | 805.3 |
| success_rps | 158.0 | 403.4 | 243.8 | 805.3 |
| sla_compliant_goodput_rps | 158.0 | 403.4 | 243.8 | 805.3 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 3.2 | 3.1 | 3.2 | 3.1 |
| p95_ms | 5.7 | 5.7 | 5.7 | 5.7 |
| p99_ms | 37.0 | 24.5 | 27.4 | 29.1 |
| p999_ms | 119.2 | 116.9 | 113.6 | 117.0 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.4 | 1.4 | 1.4 | 1.4 |

