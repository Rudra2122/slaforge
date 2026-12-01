# Run 20261201T190926Z_B1_fifo_noprotection

- target: **v2**, backend_mode: **simulated**, commit `4c146411a2` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '15', 'batch': '140'}, 'duration_s': 40.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 27495.3 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | batch | ALL |
|---|---|---|---|
| offered_rps | 15.0 | 139.4 | 154.4 |
| success_rps | 1.5 | 128.3 | 129.8 |
| sla_compliant_goodput_rps | 0.2 | 128.3 | 128.5 |
| success_rate | 0.1018 | 0.9202 | 0.8409 |
| p50_ms | 36,684.7 | 11,394.8 | 11,503.1 |
| p95_ms | 68,259.2 | 59,927.8 | 60,156.9 |
| p99_ms | 72,005.1 | 68,428.6 | 68,802.7 |
| p999_ms | 74,275.2 | 71,498.4 | 71,603.4 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 538 | 445 | 983 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 27,451.4 | 27,502.3 | 27,495.3 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 504, 'COMPLETED': 5194}
