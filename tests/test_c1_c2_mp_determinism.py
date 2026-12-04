"""P6 tests: C1-C2 multiprocessing determinism (workers=1 vs workers=2)."""

from pathlib import Path

from voiceguard.dashboard import build_report_dict
from voiceguard.pipeline import run_pipeline
from voiceguard.policy import load_policy_pack
from voiceguard.simulator import generate_dataset
from voiceguard.verify.classifiers import train_layer2_models


def test_c1_determinism_1_vs_2_workers():
    pack = load_policy_pack(Path("policies/rbi_dpdp_v1.yaml"))
    models = train_layer2_models(train_seed=1001, n_train=400)
    calls = generate_dataset(100, seed=42)
    raw = [ev for c in calls for ev in c.events]

    r1 = run_pipeline(raw, pack, models, workers=1)
    r2 = run_pipeline(raw, pack, models, workers=2)

    rep1 = build_report_dict(calls, r1, pack, seed=42)
    rep2 = build_report_dict(calls, r2, pack, seed=42)
    assert rep1["deterministic_report_hash"] == rep2["deterministic_report_hash"]
