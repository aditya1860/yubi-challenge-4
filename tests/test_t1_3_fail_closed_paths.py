"""T1.3 tests: package-relative lexicon/policy loading and fail-closed on missing/empty lexicon."""

from pathlib import Path

import pytest

from voiceguard.dashboard import build_report_dict
from voiceguard.pipeline import run_pipeline
from voiceguard.policy import load_policy_pack
from voiceguard.simulator import generate_dataset
from voiceguard.verify.classifiers import train_layer2_models
from voiceguard.verify.temporal import load_distress_keywords


def test_missing_or_empty_lexicon_raises(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        load_distress_keywords(tmp_path / "nonexistent.yaml")

    empty_lex = tmp_path / "empty.yaml"
    empty_lex.write_text("distress: {}\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_distress_keywords(empty_lex)


def test_run_from_different_cwd_identical_hash(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    pack_path = Path("policies/rbi_dpdp_v1.yaml").resolve()
    pack = load_policy_pack(pack_path)
    models = train_layer2_models(train_seed=1001, n_train=400)
    calls = generate_dataset(50, seed=42)
    raw = [ev for c in calls for ev in c.events]

    r1 = run_pipeline(raw, pack, models, workers=1)
    h1 = build_report_dict(calls, r1, pack, seed=42)["deterministic_report_hash"]

    monkeypatch.chdir(tmp_path)
    r2 = run_pipeline(raw, pack, models, workers=1)
    h2 = build_report_dict(calls, r2, pack, seed=42)["deterministic_report_hash"]
    assert h1 == h2
