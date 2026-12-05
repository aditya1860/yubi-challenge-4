# Problem 4 – AI Voice Agent Safety & Invariant Verification
Candidate Name: [FULL NAME] | Institution & Roll: [COLLEGE | ROLL]
GitHub Repository Link: [URL] | Target Commit Hash: [PENDING_FINAL_SHA]

## 1. Problem Definition
Autonomous voice agents in debt-marketplace fintech handle collections, KYC, payment follow-ups, and grievances at 100,000 calls/day (~1.16 calls/s avg, 30–50 calls/s peak, 60–150 events/call). Manual review cannot scale, while unverified agents risk RBI Fair Practices Code and DPDP Act breaches (harassment, DNC violations, premature debt disclosure, PII leakage). VoiceGuard provides continuous, differentially tested deterministic auditing with quantified statistical confidence.

## 2. Solution Approach with usecase
A compliance officer runs `voiceguard run` on daily call-event streams:
1. **Ingest & Quarantine**: Malformed events are isolated into a quarantine lane with reason codes; nothing crashes.
2. **Three-Layer Audit**: Layer-1 enforces deterministic temporal invariants; Layer-2 runs PII scanning and calibrated content classifiers; Layer-3 routes only uncertain cases (confidence 0.25–0.70) to a pluggable Judge.
3. **Fail-Closed Fusion**: Any S0 uncertainty or breach triggers `escalate`/`fail`, never `pass`.
4. **Assurance & Action**: The offline dashboard reports per-policy violation rates with 95% Wilson CIs, kill-switch rollback recommendations by agent version, and redacted per-call evidence.
*Trade-off*: `make run` audits a 5,000-call sample (<90s) for rapid CI/laptop execution, while `make bench` scales to 20,000+ calls.

## 3. User Interface Design
- **CLI**: `voiceguard run | audit | replay | bench | report | explain <call_id>`.
- **Offline Dashboard**: Self-contained `out/run/dashboard.html` (zero external CDN) displaying conservation counts, throughput, p99 latency, and per-policy 95% Wilson CIs.
- **Evidence**: `out/run/report.json` provides machine-readable aggregates and salted-redacted per-call evidence.

## 4. System Architecture & Technical Approach
- **Traces & Temporal Properties**: Each call is an immutable `CallEvent` stream. `OnlineTemporalMonitor` evaluates past-time/bounded-eventually properties in O(1) amortized state per call using precomputed rule maps and `verify/semantics.py` (YAML-lexicon fact extractor).
- **Content & Calibration**: `HashingVectorizer` (char_wb 1–3 n-grams, stateless) + `LogisticRegression` + Platt scaling (`CalibratedClassifierCV`) trained on `train_seed=1001` and evaluated on held-out `cal_seed=2002` / `test_seed=42`.
- **Statistical Assurance**: Wilson score intervals for prevalence, exact `1 - alpha^(1/n)` zero-observed upper bounds, Neyman stratified allocation (`N_h * S_h`), one-sided CUSUM for regression detection, and PSI for drift.

## 5. Invariants, Concurrency & Edge Conditions
- **I1 Idempotency**: `IdempotentSink` keys on `(call_id, policy_pack_hash, stream_hash)`; replays yield zero double-counted verdicts.
- **I2 Completeness**: Conservation law `ingested == audited + quarantined + escalated`.
- **I3 Fail-closed S0**: Judge failures on S0 policies force `escalate`.
- **I4 Determinism & I5 Order-robustness**: `crc32(call_id)` sharding + sequence sorting yield byte-identical report hashes under event permutation.
- **I6 Monitor Soundness**: Hypothesis + 10,000-trace differential testing against `oracle_check_trace`.
- **I7 PII Safety & I8 Policy Integrity**: Automated regex scan confirms zero raw PII in outputs; YAML edits alter `pack_hash`.

## 6. Empirical Benchmarks & Performance Metrics
- **Docker Demo (Linux / Python 3.11.9)**: Cold build `228.5s`, cached build `14.1s`. `5,003` calls (`audited=5000, quarantined=2, escalated=1`) in **5.20s** (**963.0 calls/s**, **p99 = 6.106 ms**, hash `61515a80b539f16b`). Docker tests: `39 passed in 117.55s` (Windows core coverage: `98%`).
- **Benchmark (`Linux-6.18.58.1-microsoft-standard-WSL2-x86_64-with-glibc2.36`, `Python 3.11.9`, `4` worker processes, `seed=42`, [bench_report.json](benchmarks/bench_report.json))**: **494.81 calls/s** (**4155.66 events/s**), **p50 = 7.099 ms**, **p95 = 9.346 ms**, **p99 = 13.032 ms**, **p99.9 = 18.994 ms**.
- **Detection Quality**: Temporal/PII policies achieved F1 >= 0.99 on held-out `seed=4004`. On the 60-sentence unique unseen development set (used during iteration; independent fresh sentences were checked separately), `POL-HARASS-006` achieved `P=1.000, R=0.867, F1=0.929, FPR=0.000` and `POL-PROMISE-007` achieved `P=1.000, R=1.000, F1=1.000, FPR=0.000` (mitigated via Layer-3 uncertainty-band escalation).
- **Limitations**: Temporal rule logic is in Python; lexicons, thresholds, and metadata are YAML; the dashboard is a static offline page.
- **Differential & Coverage**: 10,000 random traces matched the reference oracle 100%; Wilson 95% CI empirical coverage >= 93.5% over 2,000 Monte Carlo trials.

## 7. Trade-Off Analysis & Scalability Limits
`ProcessPoolExecutor` with per-worker model initialization achieves 494.81 calls/s on 4 cores (Linux / Python 3.11.9). At 10x scale (1M calls/day ≈ 11.6 calls/s avg, 300–500 calls/s peak), single-node memory and in-memory `IdempotentSink` limits require Kafka partitioned by `call_id`, stateless horizontal worker pods, ClickHouse/Parquet storage, and a token-budgeted Layer-3 Judge queue.

## 8. AI Assistance Audit Log
Built with Antigravity (Gemini). Genuine bugs caught and fixed:
1. `POL-IDV-004` vs `POL-3P-005` overlap in `temporal.py` caught by `test_invariant_i11_golden_regression_gate` (`f1=0.5714`); fixed by scoping `POL-IDV-004` before any identity check.
2. CWD-relative lexicon path in `temporal.py` silently returned `()` from other directories; fixed with package-relative path + fail-closed raise.
3. Test sentences were copied into `corpus.py` training templates, caught by the leakage test (`test_unseen_60_unique_and_leakage_free`) and removed.
4. Removing the leak exposed near-zero unseen recall; the subsequent fix briefly over-flagged negated statements, resolved via `_NEG_PROMISE_RE` negation-scope folding.
