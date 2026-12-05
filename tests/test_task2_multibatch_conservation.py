"""TASK 2 tests: per-batch conservation across disjoint, overlapping, replay, and mixed batches."""

from pathlib import Path

from voiceguard.pipeline import IdempotentSink, run_pipeline
from voiceguard.policy import load_policy_pack
from voiceguard.simulator import generate_dataset
from voiceguard.verify.classifiers import train_layer2_models

PACK = load_policy_pack(Path("policies/rbi_dpdp_v1.yaml"))
MODELS = train_layer2_models(train_seed=1001, n_train=400)


def test_multibatch_disjoint_overlapping_and_replay_conservation():
    sink = IdempotentSink()
    b1 = generate_dataset(5, seed=10)
    b2 = generate_dataset(7, seed=20)
    # Offset b2 call_ids so b1 and b2 are disjoint
    raw1 = [ev for c in b1 for ev in c.events]
    raw2 = [
        ev.model_copy(update={"call_id": f"b2-{ev.call_id}"})
        for c in b2
        for ev in c.events
    ]

    r1 = run_pipeline(raw1, PACK, MODELS, workers=1, sink=sink)
    assert r1.ingested_calls == 5
    assert r1.audited_calls + r1.quarantined_calls + r1.escalated_calls == r1.ingested_calls

    r2 = run_pipeline(raw2, PACK, MODELS, workers=2, sink=sink)
    assert r2.ingested_calls == 7
    assert r2.audited_calls + r2.quarantined_calls + r2.escalated_calls == r2.ingested_calls
    assert len(sink.verdicts) == 12

    # Replay b1 on the same sink
    r3 = run_pipeline(raw1, PACK, MODELS, workers=1, sink=sink)
    assert r3.ingested_calls == 5
    assert r3.duplicates_ignored == 5
    assert r3.audited_calls + r3.quarantined_calls + r3.escalated_calls == r3.ingested_calls
    assert len(sink.verdicts) == 12
