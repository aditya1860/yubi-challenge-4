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
