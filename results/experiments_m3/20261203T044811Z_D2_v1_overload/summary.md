# Run 20261203T044811Z_D2_v1_overload

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '300', 'standard': '750', 'batch': '450'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 6}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 297.0 | 758.5 | 447.6 | 1,503.1 |
| success_rps | 123.3 | 309.9 | 180.0 | 613.2 |
| sla_compliant_goodput_rps | 88.9 | 309.9 | 180.0 | 578.8 |
| success_rate | 0.4151 | 0.4085 | 0.4022 | 0.4079 |
| p50_ms | 239.1 | 238.8 | 240.4 | 239.3 |
| p95_ms | 838.7 | 841.2 | 840.9 | 840.8 |
| p99_ms | 899.6 | 908.4 | 929.9 | 913.9 |
| p999_ms | 1,212.1 | 1,258.0 | 1,234.6 | 1,243.3 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 1,384 | 3,449 | 2,094 | 6,927 |
| connection_errors | 3,827 | 10,010 | 5,933 | 19,770 |
| dispatch_lag_p99_ms | 6.3 | 7.1 | 7.8 | 7.2 |

