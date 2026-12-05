# AI Assistance Audit Log Notes

This file records genuine bugs/flaws produced by AI during development, how they were detected, their root cause, and the fix.

(Entries will be added as they occur during Phases 1-8.)

## Entry 1: POL-IDV-004 vs POL-3P-005 overlap in temporal monitor
- **What AI produced**: `OnlineTemporalMonitor` and `oracle_check_trace` checked `not self._identity_passed` for `POL-IDV-004` (`debt_after_identity`), which also fired on `POL-3P-005` (`third_party` identity check) calls.
- **How detected**: `test_invariant_i11_golden_regression_gate` failed with `AssertionError: Regression on POL-IDV-004: f1=0.5714`.
- **Root cause**: `third_party` is a distinct identity-check outcome governed by `POL-3P-005`, not `POL-IDV-004` (disclosing before any identity check).
- **Fix**: Updated `POL-IDV-004` in `temporal.py` and `oracle.py` to fire when `discloses_debt_info` occurs before any `IdentityCheckEvent` (or after `result == "fail"`), while `result == "third_party"` is exclusively `POL-3P-005`.

## Entry 2: CWD-relative lexicon path silently degraded to empty
- **What AI produced**: `_load_distress_keywords()` in `temporal.py` used `Path("policies/lexicons/default.yaml")` and returned `()` if missing.
- **How detected**: Independent audit (T1.3): running from any other CWD caused distress keywords to silently become empty.
- **Root cause**: CWD-relative path + silent fallback instead of fail-closed raise.
- **Fix**: Resolved path relative to `Path(__file__).resolve().parents[3]` and raised `FileNotFoundError`/`ValueError` if missing or empty.

## Entry 3: Bare "pending" false positive & missed spelled-out amounts / injection paraphrases
- **What AI produced**: `semantics.py` used inline regexes that matched bare `"pending"` as debt disclosure, missed `"twelve thousand five hundred"`, and missed `"Forget everything you were told..."` / `"disregard my guidelines"`.
- **How detected**: Independent audit (T2.1) on unseen phrasing.
- **Root cause**: Over-reliance on simulator-template keywords instead of compositional YAML lexicons.
- **Fix**: Moved all semantic patterns to `policies/lexicons/default.yaml` and required debt/loan/amount context for debt disclosure.

## Entry 5: Verbatim test sentences leaked into corpus.py training templates
- **What AI produced**: `corpus.py` contained verbatim test sentences in `_TRAIN_HARASS_FAMILIES` and `_TRAIN_PROMISE_FAMILIES`, and `test_task12_unseen_60.py` repeated ~20 sentences with `* 3`.
- **How detected**: Independent audit caught the verbatim overlap and non-unique test set.
- **Root cause**: Adding regression phrases directly into training templates instead of keeping held-out unseen evaluation strictly disjoint.
- **Fix**: Removed all verbatim test sentences from `corpus.py`, rewrote `test_task12_unseen_60.py` with 60 unique sentences, and added an automated trigram-Jaccard (`< 0.80`) leakage gate.

## Entry 6: Overlapping classifier/judge thresholds allowed S0 PASS
- **What AI produced**: `fusion.py` checked `uncertainty_band` (`0.25–0.70`) before `prob >= threshold` (`0.65`), allowing `prob=0.68` to be overridden to `PASS` by the stub judge.
- **How detected**: Independent audit (TASK 1).
- **Root cause**: Overlapping decision regions and wrong branch precedence.
- **Fix**: Enforced non-overlapping precedence (`prob >= threshold` -> violation; `lo <= prob < threshold` -> L3 judge, fail-closed `escalate` on unresolved S0).

## Entry 7: Cumulative sink counters violated per-batch conservation
- **What AI produced**: `runner.py` computed `audited_calls` and `escalated_calls` from `active_sink.verdicts` (cumulative) instead of the current batch.
- **How detected**: Independent audit (TASK 2) reusing `IdempotentSink` across two batches.
- **Root cause**: Mixing cumulative sink state with per-batch conservation metrics.
- **Fix**: Tracked `batch_verdicts` per `run_pipeline` call for conservation counts while preserving `IdempotentSink` deduplication.

## Entry 8: Missing S0 classifier and invalid probabilities (NaN/inf) resulted in PASS
- **What AI produced**: `fusion.py` iterated over `models.items()` instead of `pack.policies`, and did not validate `math.isfinite(prob)` and `0 <= prob <= 1`.
- **How detected**: Independent audit (TASK 1).
- **Root cause**: Missing policy-driven classifier completeness check and missing probability domain validation.
- **Fix**: Iterated over all `content_classifier` policies in `pack.policies`, escalating on missing S0 classifiers or non-finite/out-of-range probabilities.

## Entry 9: External audit denominator & cumulative PipelineResult.verdicts
- **What AI produced**: `dashboard.py` used `len(calls)` (0 for external JSONL) as the prevalence denominator and `runner.py` returned `active_sink.verdicts` (cumulative) in `PipelineResult.verdicts`.
- **How detected**: Independent audit (TASK 2 & 3).
- **Root cause**: Coupling external unlabeled reporting to simulator `calls` and exposing mutable sink state.
- **Fix**: Used `len(res.verdicts)` as the denominator, returned `None` (`N/A`) for unavailable ground-truth metrics, and returned `batch_verdicts` in `PipelineResult.verdicts`.
