# Run 20261203T044443Z_E_v1_rps1200

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '240', 'standard': '600', 'batch': '360'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 4}
- **valid: False** generator loop lag p99 104.1 ms >= 50 ms (add --gen-procs)
- **saturated:** server saturated: requests waited up to p99 23709 ms for one of 2000 in-flight slots (latency still counted from intended send)

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 238.6 | 608.5 | 361.8 | 1,208.9 |
| success_rps | 238.0 | 607.1 | 360.8 | 1,206.0 |
| sla_compliant_goodput_rps | 7.0 | 55.9 | 360.8 | 423.8 |
| success_rate | 0.9975 | 0.9976 | 0.9974 | 0.9975 |
| p50_ms | 13,704.3 | 13,722.9 | 13,723.1 | 13,721.4 |
| p95_ms | 25,666.7 | 25,596.6 | 25,701.9 | 25,644.3 |
| p99_ms | 28,450.4 | 28,513.1 | 28,321.6 | 28,450.0 |
| p999_ms | 32,092.3 | 32,282.1 | 32,042.2 | 32,284.2 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 17 | 37 | 24 | 78 |
| connection_errors | 1 | 6 | 4 | 11 |
| dispatch_lag_p99_ms | 23,684.4 | 23,744.1 | 23,776.3 | 23,748.0 |

