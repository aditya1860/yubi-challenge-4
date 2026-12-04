# AI Assistance Audit Log Notes

This file records genuine bugs/flaws produced by AI during development, how they were detected, their root cause, and the fix.

(Entries will be added as they occur during Phases 1-8.)

## Entry 1: POL-IDV-004 vs POL-3P-005 overlap in temporal monitor
- **What AI produced**: `OnlineTemporalMonitor` and `oracle_check_trace` checked `not self._identity_passed` for `POL-IDV-004` (`debt_after_identity`), which also fired on `POL-3P-005` (`third_party` identity check) calls.
- **How detected**: `test_invariant_i11_golden_regression_gate` failed with `AssertionError: Regression on POL-IDV-004: f1=0.5714`.
- **Root cause**: `third_party` is a distinct identity-check outcome governed by `POL-3P-005`, not `POL-IDV-004` (disclosing before any identity check).
- **Fix**: Updated `POL-IDV-004` in `temporal.py` and `oracle.py` to fire when `discloses_debt_info` occurs before any `IdentityCheckEvent` (or after `result == "fail"`), while `result == "third_party"` is exclusively `POL-3P-005`.
