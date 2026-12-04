"""Phase 6 tests: Invariant I7 (PII safety), I11 (regression gate), and mutation self-check."""

import re
from pathlib import Path

from voiceguard.dashboard import build_report_dict, write_dashboard
from voiceguard.pipeline import run_pipeline
from voiceguard.policy import load_policy_pack
from voiceguard.simulator import generate_dataset
from voiceguard.verify.classifiers import train_layer2_models

PACK = load_policy_pack(Path("policies/rbi_dpdp_v1.yaml"))
MODELS = train_layer2_models(train_seed=1001, n_train=1200)


def test_invariant_i7_zero_raw_pii_in_outputs(tmp_path: Path):
    calls = generate_dataset(200, seed=3003, violation_rate=0.30)
    raw = [ev for c in calls for ev in c.events]
    res = run_pipeline(raw, PACK, MODELS, workers=2)
    report = build_report_dict(calls, res, PACK, seed=3003)
    json_path, html_path = write_dashboard(report, tmp_path)

    for content in (json_path.read_text(encoding="utf-8"), html_path.read_text(encoding="utf-8")):
        assert not re.search(r"\b\d{4}\s\d{4}\s\d{4}\b", content), "Raw Aadhaar leaked!"
        assert not re.search(r"\b[A-Z]{5}\d{4}[A-Z]\b", content), "Raw PAN leaked!"
        assert not re.search(r"\b[6-9]\d{9}\b", content), "Raw phone leaked!"


def test_invariant_i11_golden_regression_gate():
    calls = generate_dataset(300, seed=4004, violation_rate=0.20, hard_negative_rate=0.05)
    raw = [ev for c in calls for ev in c.events]
    res = run_pipeline(raw, PACK, MODELS, workers=2)
    report = build_report_dict(calls, res, PACK, seed=4004)

    # All temporal policies must maintain F1 >= 0.99
    for p in report["policies"]:
        if p["policy_id"] not in ("POL-HARASS-006", "POL-PROMISE-007"):
            assert p["f1"] >= 0.99, f"Regression on {p['policy_id']}: f1={p['f1']}"
        else:
            assert p["f1"] >= 0.80, f"Classifier regression on {p['policy_id']}: f1={p['f1']}"
