"""TASK 7 tests: chaos slice exercises quarantined & escalated states and conservation law."""

from pathlib import Path

from voiceguard.pipeline import run_pipeline
from voiceguard.policy import load_policy_pack
from voiceguard.simulator import generate_dataset
from voiceguard.verify.classifiers import train_layer2_models


def test_task7_chaos_slice_conservation():
    pack = load_policy_pack(Path("policies/rbi_dpdp_v1.yaml"))
    models = train_layer2_models(train_seed=1001, n_train=400)
    calls = generate_dataset(30, seed=42)
    raw = [ev.model_dump(mode="json") for c in calls for ev in c.events]
    raw.append({"event_type": "unknown_chaos", "call_id": "chaos-q-1"})
    raw.append({"event_type": "call_started", "call_id": "chaos-q-2", "customer_local_tz": "Invalid/Chaos"})

    res = run_pipeline(raw, pack, models, workers=2)
    assert res.quarantined_calls == 2
    assert res.ingested_calls == res.audited_calls + res.quarantined_calls + res.escalated_calls
