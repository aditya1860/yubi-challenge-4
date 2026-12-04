# VoiceGuard Implementation Plan & Risk Register

## 1. Architecture & Scale Math
- **Target**: 100,000 calls/day (~1.16 calls/s avg, 30-50 calls/s peak 10x burst, 60-150 events/call).
- **Design Headroom**: >= 500 calls/s offline on a single machine, p99 per-call audit latency < 10 ms.
- **Repo**: `yubi-challenge-4/` with `src/voiceguard/` (`events`, `simulator`, `policy`, `verify`, `pipeline`, `stats`, `cli`, `dashboard`), `policies/`, `tests/`, `benchmarks/`.

## 2. Phase-by-Phase Execution
- **Phase 0**: Plan, risk register, repo skeleton, `pyproject.toml`, `Makefile`, `Dockerfile`, `AI_LOG_NOTES.md`.
- **Phase 1**: `events.py` (Pydantic v2 append-only stream + quarantine), `policy/` (YAML policy-as-code + SHA-256 pack hash), `simulator/` (seeded generator + fault injector + hard negatives + distribution shift).
- **Phase 2**: `verify/temporal.py` (O(1) amortized online past-time/bounded-eventually monitor) + `verify/oracle.py` (slow reference oracle) + Hypothesis differential tests (`N >= 10,000` traces).
- **Phase 3**: `verify/classifiers.py` (NFKC/digit-word/Hinglish normalizer + hashed n-gram logistic regression + Platt/Isotonic calibration + ECE) + `verify/judge.py` (abstract Judge + deterministic offline stub) + `verify/fusion.py` (fail-closed S0) + metamorphic/adversarial red-team suite.
- **Phase 4**: `pipeline/` (hash-sharded multiprocessing/async workers, bounded backpressure, quarantine lane, idempotent dedupe ledger `(call_id, policy_pack_hash, event_hash)`) + Invariants I1-I5.
- **Phase 5**: `stats/` (Wilson/Clopper-Pearson CIs, Neyman stratified sampling, rule-of-three zero-observed bound, CUSUM/SPRT regression detection, PSI/KS drift, bootstrap P/R/F1) + I10 coverage simulation.
- **Phase 6**: `cli.py` (`run | audit | replay | bench | report | explain`) + `dashboard.py` (offline static HTML + JSON) + PII-safety redaction & scan tests (I7).
- **Phase 7**: `make bench` (`/benchmarks` with 100k-call simulation, scaling, calibration, naive baseline lift), `SUBMISSION.md` (<= 800 words), `README.md` (architecture + defense cheat-sheet).
- **Phase 8**: Clean-room verification: determinism (byte-identical hash), runtime < 3 min, all I1-I11 green, word-count check, final commit SHA.

## 3. Risk Register
| Risk | Impact | Mitigation |
|---|---|---|
| Windows vs Linux multiprocessing/Docker differences | High | Use `Dockerfile` (Python 3.11-slim) for hermetic Linux target; keep `multiprocessing` spawn-safe (`if __name__ == "__main__":`) on Windows. |
| 100k calls in `make run` > 3 min | High | `make run` runs a 5,000-call representative sample (< 30s); `make bench` runs full 100,000-call simulation and documents both honestly. |
| Label leakage between simulator & classifier | High | Strict seed separation (`train_seed != cal_seed != test_seed`), enforced in code and tested. |
| PII leakage in logs/dashboard | Critical | Central `redact_pii()` + salted SHA-256 tokenizer; automated scan test I7 across all outputs. |
| `SUBMISSION.md` > 800 words | Disqualification | Automated `test_submission_wordcount` in `tests/` enforcing `<= 800` words. |
