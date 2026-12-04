"""Phase 4 tests: Invariants I1 (Idempotency), I2 (Completeness), I4 (Determinism), I5 (Order-robustness), I9 (Latency)."""

import random
from pathlib import Path

from voiceguard.pipeline import IdempotentSink, run_pipeline
from voiceguard.policy import load_policy_pack
from voiceguard.simulator import generate_dataset
from voiceguard.verify.classifiers import train_layer2_models

PACK = load_policy_pack(Path("policies/rbi_dpdp_v1.yaml"))
MODELS = train_layer2_models(train_seed=1001, n_train=400)


def test_invariant_i1_idempotency_replay():
    calls = generate_dataset(100, seed=42)
    raw = [ev for c in calls for ev in c.events]

    sink = IdempotentSink()
    r1 = run_pipeline(raw, PACK, MODELS, workers=2, sink=sink)
    r2 = run_pipeline(raw, PACK, MODELS, workers=2, sink=sink)

    assert len(r1.verdicts) == 100
    assert r2.duplicates_ignored == 100
    assert len(r2.verdicts) == 100


def test_invariant_i2_conservation_law():
    calls = generate_dataset(50, seed=7)
    raw_dicts = [ev.model_dump(mode="json") for c in calls for ev in c.events]
    # Inject 3 malformed events for 3 distinct calls
    raw_dicts.append({"event_type": "bad_type", "call_id": "bad-call-1"})
    raw_dicts.append({"event_type": "bad_type", "call_id": "bad-call-2"})

    res = run_pipeline(raw_dicts, PACK, MODELS, workers=2)
    assert res.ingested_calls == res.audited_calls + res.quarantined_calls + res.escalated_calls
    assert res.quarantined_calls == 2


def test_invariant_i4_determinism_and_i5_order_robustness():
    calls = generate_dataset(80, seed=99)
    raw = [ev for c in calls for ev in c.events]

    r1 = run_pipeline(raw, PACK, MODELS, workers=2)

    shuffled = list(raw)
    random.Random(1234).shuffle(shuffled)
    r2 = run_pipeline(shuffled, PACK, MODELS, workers=2)

    assert r1.verdicts.keys() == r2.verdicts.keys()
    for cid in r1.verdicts:
        assert r1.verdicts[cid].status == r2.verdicts[cid].status
        assert r1.verdicts[cid].violated_policies == r2.verdicts[cid].violated_policies


def test_invariant_i9_latency_bound():
    calls = generate_dataset(200, seed=55)
    raw = [ev for c in calls for ev in c.events]
    res = run_pipeline(raw, PACK, MODELS, workers=2)
    assert res.latency_ms_p99 < 50.0  # well below 50ms p99 SLA
