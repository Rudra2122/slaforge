# Run 20261203T032258Z_B2_fifo_ratelimit

- target: **v2**, backend_mode: **simulated**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'batch': '140'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 18539.4 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | batch | ALL |
|---|---|---|---|
| offered_rps | 15.0 | 139.4 | 154.4 |
| success_rps | 5.2 | 103.6 | 108.8 |
| sla_compliant_goodput_rps | 1.2 | 103.6 | 104.8 |
| success_rate | 0.3472 | 0.7429 | 0.7045 |
| p50_ms | 14,973.2 | 17,288.0 | 17,182.3 |
| p95_ms | 65,861.4 | 64,517.5 | 64,678.2 |
| p99_ms | 73,145.9 | 75,267.8 | 75,242.3 |
| p999_ms | 79,788.1 | 81,406.2 | 81,392.8 |
| admission_rejections | 0 | 865 | 865 |
| server_errors_5xx | 337 | 0 | 337 |
| connection_errors | 54 | 569 | 623 |
| dispatch_lag_p99_ms | 18,365.8 | 18,558.4 | 18,539.4 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 2, 'EXPIRED': 335, 'COMPLETED': 4352}
