# VoiceGuard Invariant Traceability Matrix (I1–I11)

| ID | Requirement | Implementation | Automated Test | Failure Scenario | Status |
|---|---|---|---|---|---|
| **I1** | Idempotency on replay/duplicates | `pipeline/runner.py` (`IdempotentSink` keyed on `(call_id, pack_hash, stream_hash)`) | `test_invariant_i1_idempotency_replay` | Replaying stream N times | **PASS** |
| **I2** | Completeness (`ingested == audited + quarantined + escalated`) | `pipeline/runner.py`, `events.py` (`parse_event`) | `test_invariant_i2_conservation_law`, `test_task7_chaos_conservation` | Malformed events / invalid TZ | **PASS** |
| **I3** | Fail-closed on S0 | `verify/fusion.py` (`audit_call_events`) | `test_invariant_i3_fail_closed_s0` | Layer-3 Judge timeout/exception | **PASS** |
| **I4** | Determinism (same seed => byte-identical hash) | `dashboard.py`, `pipeline/runner.py` (`crc32` shard) | `test_invariant_i4_determinism_and_i5_order_robustness`, `test_c1_determinism_1_vs_2_workers` | Repeated runs / 1 vs N workers | **PASS** |
| **I5** | Order-robustness | `verify/fusion.py` (`sorted(events, key=seq)`) | `test_invariant_i4_determinism_and_i5_order_robustness` | Permuted event arrival order | **PASS** |
| **I6** | Monitor soundness vs reference oracle | `verify/temporal.py` vs `verify/oracle.py` | `test_hypothesis_monitor_matches_oracle`, `test_10000_random_traces_differential` | 10,000+ random & Hypothesis traces | **PASS** |
| **I7** | PII safety (zero raw PII in outputs) | `verify/pii.py` (`redact_pii` + salted SHA-256) | `test_invariant_i7_zero_raw_pii_in_outputs`, `test_obfuscated_pii_redaction_property` | Spaced/digit-word/PAN/+91 PII | **PASS** |
| **I8** | Policy-pack integrity | `policy/loader.py` (`pack_hash` SHA-256) | `test_policy_pack_hash_changes_on_edit` | Editing YAML policy parameter | **PASS** |
| **I9** | Latency bound (p99 < SLA) | `pipeline/runner.py` (`ProcessPoolExecutor`) | `test_invariant_i9_latency_bound` | 200-call / 20k-call load | **PASS** |
| **I10** | Statistical validity (95% Wilson CI coverage) | `stats/assurance.py` (`wilson_ci`) | `test_invariant_i10_wilson_ci_empirical_coverage` | 2,000 Monte Carlo binomial trials | **PASS** |
| **I11** | Zero-regression gate | `dashboard.py`, `verify/` | `test_invariant_i11_golden_regression_gate` | Held-out `seed=4004` evaluation | **PASS** |
