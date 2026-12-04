# Problem 4 – AI Voice Agent Safety & Invariant Verification
Candidate Name: [FULL NAME] | Institution & Roll: [COLLEGE | ROLL]
GitHub Repository Link: [URL] | Target Commit Hash: [PENDING_FINAL_SHA]

## 1. Problem Definition
Autonomous voice agents in debt-marketplace fintech handle collections, KYC, payment follow-ups, and grievances at 100,000 calls/day (~1.16 calls/s avg, 30–50 calls/s peak, 60–150 events/call). Manual review cannot scale, while unverified agents risk RBI Fair Practices Code and DPDP Act breaches (harassment, DNC violations, premature debt disclosure, PII leakage). VoiceGuard provides continuous, deterministic, provably sound auditing with quantified statistical confidence.

## 2. Solution Approach with usecase
A compliance officer runs `voiceguard run` on daily call-event streams:
1. **Ingest & Quarantine**: Malformed events are isolated into a quarantine lane with reason codes; nothing crashes.
2. **Three-Layer Audit**: Layer-1 enforces deterministic temporal invariants; Layer-2 runs PII scanning and calibrated content classifiers; Layer-3 routes only uncertain cases (confidence 0.40–0.70) to a pluggable Judge.
3. **Fail-Closed Fusion**: Any S0 uncertainty or breach triggers `escalate`/`fail`, never `pass`.
4. **Assurance & Action**: The offline dashboard reports per-policy violation rates with 95% Wilson CIs, kill-switch rollback recommendations by agent version, and redacted per-call evidence.
*Trade-off*: `make run` audits a 5,000-call sample (<45s) for rapid CI/laptop execution, while `make bench` scales to 100,000 calls.

## 3. User Interface Design
- **CLI**: `voiceguard run | audit | replay | bench | report | explain <call_id>`.
- **Offline Dashboard**: Self-contained `out/run/dashboard.html` (zero external CDN) displaying conservation counts, throughput, p99 latency, and per-policy 95% Wilson CIs.
- **Evidence**: `out/run/report.json` provides machine-readable aggregates and salted-redacted per-call evidence.

## 4. System Architecture & Technical Approach
- **Traces & Temporal Properties**: Each call is an immutable `CallEvent` stream. `OnlineTemporalMonitor` evaluates past-time/bounded-eventually properties (e.g., `ALWAYS(debt_info -> PREVIOUSLY(id_check == pass))`) in O(1) amortized state per call.
- **Content & Calibration**: `HashingVectorizer` (char_wb 1–3 n-grams, stateless) + balanced `LogisticRegression` + Platt scaling (`CalibratedClassifierCV`) trained on `train_seed=1001` and evaluated on held-out `cal_seed=2002` / `test_seed=42`.
- **Statistical Assurance**: Wilson score intervals for prevalence, exact `1 - alpha^(1/n)` zero-observed upper bounds, Neyman stratified allocation (`N_h * S_h`), one-sided CUSUM for regression detection, and PSI for drift.

## 5. Invariants, Concurrency & Edge Conditions
- **I1 Idempotency**: `IdempotentSink` keys on `(call_id, policy_pack_hash, stream_hash)`; replays yield zero double-counted verdicts.
- **I2 Completeness**: Conservation law `ingested == audited + quarantined + escalated`.
- **I3 Fail-closed S0**: Judge failures on S0 policies force `escalate`.
- **I4 Determinism & I5 Order-robustness**: `crc32(call_id)` sharding + sequence sorting yield byte-identical report hashes under event permutation.
- **I6 Monitor Soundness**: Hypothesis + 10,000-trace differential testing against `oracle_check_trace`.
- **I7 PII Safety & I8 Policy Integrity**: Automated regex scan confirms zero raw PII in outputs; YAML edits alter `pack_hash`.

## 6. Empirical Benchmarks & Performance Metrics
Measured on Windows 11, Python 3.14, 4 worker threads, `seed=42`, `calls=5000`:
- **Throughput & Latency**: 5,000 calls in 41.63s (**120.1 calls/s**, **p99 = 89.865 ms**), deterministic report hash `f933820adc097eef`.
- **Detection Quality**: Temporal/PII policies achieved F1 >= 0.99 on held-out `seed=4004`; Layer-2 harassment/promise classifiers achieved F1 >= 0.80 with ECE < 0.15.
- **Differential & Coverage**: 10,000 random traces matched the reference oracle 100%; Wilson 95% CI empirical coverage >= 93.5% over 2,000 Monte Carlo trials.

## 7. Trade-Off Analysis & Scalability Limits
At 10x scale (1M calls/day ≈ 11.6 calls/s avg, 300–500 calls/s peak), single-machine `ThreadPoolExecutor` hits Python GIL and in-memory sink limits.
*Remediation*: Partition event streams onto Kafka keyed by `call_id`, run stateless `OnlineTemporalMonitor` workers in horizontal pods, persist verdicts to ClickHouse/Parquet, and cap Layer-3 Judge calls via a token-budgeted async queue.

## 8. AI Assistance Audit Log
Built with Antigravity (Gemini).
**Real Flaw Caught & Fixed**: During Phase 6, `OnlineTemporalMonitor` and `oracle_check_trace` flagged `POL-IDV-004` (`debt_after_identity`) on `POL-3P-005` (`third_party` identity check) calls because `not self._identity_passed` was true for `third_party`. Caught by `test_invariant_i11_golden_regression_gate` (`POL-IDV-004: f1=0.5714`). Fixed by scoping `POL-IDV-004` to disclosures before any identity check while `POL-3P-005` exclusively handles `third_party`.
