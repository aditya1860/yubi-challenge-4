# VoiceGuard Live Defense Q&A & Constraint-Change Drills

## 25 Likely Defense Questions
1. **Why 3 layers instead of an LLM for everything?** LLMs cost ~\$0.002/call and 500ms+ latency; Layer-1 (O(1) temporal) + Layer-2 (calibrated n-gram) handle >95% of calls in <10ms, routing only the 0.40–0.70 uncertainty band to Layer-3.
2. **How do you prove Layer-1 is bug-free?** Differential testing (`test_temporal_differential.py`) against a slow O(N²) declarative oracle over 10,000+ random traces + Hypothesis property tests.
3. **Why `crc32(call_id)` sharding?** Python's `hash()` is randomized per process (`PYTHONHASHSEED`); `crc32` is deterministic across workers and runs.
4. **How do you guarantee zero double-counted verdicts on replay?** `IdempotentSink` keys on `(call_id, policy_pack_hash, stream_hash)`.
5. **What if events arrive out of order?** `audit_call_events` sorts by `seq` and `stream_hash` is computed over sorted events, so out-of-order arrival yields the identical verdict (I5).
6. **What if an S0 policy's Layer-3 Judge times out?** Fail-closed: `status` becomes `"escalate"`, never `"pass"` (I3).
7. **How do you prevent label leakage?** `AgentUtteranceEvent` has zero oracle flags; `verify/semantics.py` derives facts from text + ASR confidence only; `train_seed=1001`, `cal_seed=2002`, `test_seed=42/4004` are strictly disjoint.
8. **How do you handle obfuscated PII?** `verify/pii.py` matches spaced digits, `+91`, digit-words (`four one two three`), and spaced PANs, redacting with salted SHA-256 tokens.
9. **Why Wilson CI instead of Wald?** Wald collapses to `[0, 0]` when `k=0` or `p` is near 0/1; Wilson has proper coverage near boundaries (verified in I10).
10. **What if 0 violations are observed in `n` samples?** Report the exact upper bound `1 - alpha^(1/n)` (rule of three).
11. **How do you allocate human-review budget?** Neyman stratified allocation proportional to `N_h * S_h`.
12. **How do you detect agent-version regressions fast?** One-sided upward CUSUM on per-version violation rates.
13. **How do you detect input/ASR drift?** Population Stability Index (PSI) on ASR confidence and feature distributions.
14. **How do you handle DST and midnight-crossing UTC?** `RollingFrequencyStore` converts `ts` to `customer_local_tz` via `zoneinfo.ZoneInfo` before computing local calendar date.
15. **What if a timezone string is invalid?** `CallStartedEvent` validator rejects it into the quarantine lane with `SCHEMA_VALIDATION_ERROR`.
16. **Why `HashingVectorizer` over `TfidfVectorizer`?** Stateless, fixed memory, zero vocabulary leakage across splits.
17. **How do you calibrate Layer-2?** Platt scaling (`CalibratedClassifierCV(method="sigmoid")`) + ECE reliability bins.
18. **What is the conservation law?** `ingested == audited + quarantined + escalated` (I2).
19. **How do you version policies?** `load_policy_pack` computes a canonical SHA-256 `pack_hash` over YAML + lexicons; every verdict carries `pack_hash` (I8).
20. **How do you test adversarial robustness?** Metamorphic mutators (casing, leetspeak, spacing, zero-width chars) + Hypothesis PII property tests.
21. **How do you test your test suite?** Mutation self-check (`test_d4_mutation_self_check_kill_rate`) injecting deliberate bugs.
22. **Why `SUBMISSION.md` word-count test?** Enforces <=800 words and `FINAL=1` placeholder check in CI.
23. **What is the current bottleneck?** Single-machine Python GIL and in-memory sink at >500 calls/s.
24. **What breaks at 10x (1M calls/day)?** Single-node memory/CPU; remediated by Kafka partitioned by `call_id`, stateless worker pods, and ClickHouse/Parquet sink.
25. **How do you add a new policy?** Add YAML entry in `policies/rbi_dpdp_v1.yaml` + lexicon in `policies/lexicons/default.yaml`.

## 5 Constraint-Change Drills
1. **Add a new policy live**: Edit `policies/rbi_dpdp_v1.yaml` -> `pack_hash` updates automatically -> `make test`.
2. **Double the volume (200k/day)**: Increase worker count / horizontal pods partitioned by `crc32(call_id)`.
3. **New language (e.g., Marathi)**: Add Marathi terms to `policies/lexicons/default.yaml` and `corpus.py`.
4. **Stricter latency SLA (p99 < 20ms)**: Lower `uncertainty_band` width or route S1/S2 async while keeping S0 synchronous.
5. **New regulator (e.g., SEBI)**: Add a new policy pack YAML `policies/sebi_v1.yaml` and pass `--policy policies/sebi_v1.yaml`.
