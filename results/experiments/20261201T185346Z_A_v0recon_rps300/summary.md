# Run 20261201T185346Z_A_v0recon_rps300

- target: **v1**, backend_mode: **v1-mock-instant**, commit `042e7273aa`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '60', 'standard': '150', 'batch': '90'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 20070.6 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 59.6 | 149.7 | 90.1 | 299.4 |
| success_rps | 58.6 | 147.5 | 88.7 | 294.8 |
| sla_compliant_goodput_rps | 1.3 | 13.7 | 88.7 | 103.7 |
| success_rate | 0.9832 | 0.9853 | 0.9845 | 0.9846 |
| p50_ms | 17,601.5 | 17,828.0 | 17,165.6 | 17,501.2 |
| p95_ms | 39,427.2 | 40,780.6 | 39,689.4 | 40,197.1 |
| p99_ms | 48,334.0 | 49,885.7 | 49,210.3 | 49,740.3 |
| p999_ms | 56,829.3 | 57,926.2 | 56,517.0 | 57,050.4 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 23 | 58 | 36 | 117 |
| connection_errors | 7 | 8 | 6 | 21 |
| dispatch_lag_p99_ms | 20,075.7 | 20,075.2 | 20,012.4 | 20,070.6 |

