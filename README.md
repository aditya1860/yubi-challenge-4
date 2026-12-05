# VoiceGuard — AI Voice Agent Safety & Invariant Verification

Continuous, deterministic audit framework verifying autonomous debt-marketplace voice-agent calls (100,000 calls/day ≈ 1.16 calls/s avg, 30–50 calls/s peak) against RBI Fair Practices Code and DPDP privacy norms.

## Architecture Flow

```mermaid
flowchart LR
  A[Call Event Stream] --> B[Pydantic Validator + Quarantine Lane]
  B --> C[CRC32 Shard by call_id]
  C --> D1[Layer 1: O(1) Temporal Monitor]
  D1 --> D2[Layer 2: PII Scanner + Calibrated Classifiers]
  D2 --> D3[Layer 3: Pluggable Judge on Uncertainty Band]
  D3 --> E[Fail-Closed S0 Fusion]
  E --> F[Idempotent Sink: call_id + pack_hash + stream_hash]
  F --> G[Stats: Wilson CI, Neyman, CUSUM, PSI]
  G --> H[Offline HTML Dashboard + JSON Report]
```

## One-Command Run

```bash
make run
# or on Linux/macOS:
PYTHONPATH=src python -m voiceguard.cli run --calls 5000 --seed 42 --out out/run
# or on Windows CMD:
set PYTHONPATH=src && python -m voiceguard.cli run --calls 5000 --seed 42 --out out/run
# audit external JSONL events:
PYTHONPATH=src python -m voiceguard.cli audit --input examples/sample_calls.jsonl --out out/ext
```

**Expected output** (Docker / Python 3.11.9: `5,003` calls: `audited=5000, quarantined=2, escalated=1`, `4.84s`, `1033.2 calls/s`, deterministic hash `9c0633b8dcdf2d1c`):
- `out/run/report.json` (deterministic SHA-256 hash `9c0633b8dcdf2d1c...`)
- `out/run/dashboard.html` (self-contained offline HTML dashboard)

## Docker Targets
```bash
docker build -t voiceguard-final .                 # runtime target (requirements.lock only)
docker run --rm --network none voiceguard-final
docker build --target test -t voiceguard-test .    # test target (includes dev deps)
docker run --rm --network none voiceguard-test
```

```bash
make test    # python -m pytest -q
make bench   # PYTHONPATH=src python -m voiceguard.cli bench --calls 100000 --seed 42 --out benchmarks
```

## Repo Map
- `policies/rbi_dpdp_v1.yaml`: 14 declarative policies (S0–S2)
- `src/voiceguard/events.py`: Immutable Pydantic v2 event models + quarantine
- `src/voiceguard/simulator/`: Seeded call generator, 14 fault types, hard negatives, distribution shift
- `src/voiceguard/verify/`: Layer-1 `OnlineTemporalMonitor` + `oracle.py`, Layer-2 `classifiers.py` + `pii.py`, Layer-3 `judge.py`, `fusion.py`
- `src/voiceguard/pipeline/`: Hash-sharded parallel workers + `IdempotentSink`
- `src/voiceguard/stats/`: Wilson CI, Neyman allocation, zero-observed bound, CUSUM, PSI
- `src/voiceguard/dashboard.py` & `cli.py`: Offline dashboard + CLI

## Add a New Policy in < 5 Minutes
1. Add a YAML entry under `policies:` in `policies/rbi_dpdp_v1.yaml` with `id`, `severity`, `type`, `detection.kind`, `detection.rule`, `params`, and `remediation`.
2. Add the rule handler in `OnlineTemporalMonitor.step()` (if temporal) or `train_layer2_models()` (if content).
3. `load_policy_pack()` automatically updates `pack_hash` (Invariant I8).

## Defense Cheat-Sheet
- **Why `crc32(call_id)` sharding?** Python's `hash()` is randomized per process; `zlib.crc32` is deterministic across runs/workers.
- **Why O(1) online monitor + slow oracle?** Online monitor runs in single-pass O(1) state per call; differential testing against the O(N²) oracle on 10,000+ traces empirically verifies agreement (I6).
- **Why fail-closed S0?** Any uncertain or errored S0 evaluation routes to `escalate`, never `pass` (I3).
- **Why `IdempotentSink` keyed on `(call_id, pack_hash, stream_hash)`?** Guarantees zero double-counted verdicts on replay (I1) and order-robustness (I5).
