"""TASK 2 & 3 tests: external audit denominator/unavailable metrics and batch isolation."""

from pathlib import Path

from voiceguard.dashboard import build_report_dict, write_dashboard
from voiceguard.pipeline import IdempotentSink, run_pipeline
from voiceguard.policy import load_policy_pack
from voiceguard.simulator import generate_dataset
from voiceguard.verify.classifiers import train_layer2_models

PACK = load_policy_pack(Path("policies/rbi_dpdp_v1.yaml"))
MODELS = train_layer2_models(train_seed=1001, n_train=400)


def test_external_audit_denominator_and_unavailable_metrics(tmp_path: Path):
    calls = generate_dataset(10, seed=42)
    raw = [ev for c in calls for ev in c.events]
    res = run_pipeline(raw, PACK, MODELS, workers=1)
    # Simulate external unlabeled audit (calls=[])
    report = build_report_dict([], res, PACK, seed=0)
    for p in report["policies"]:
        assert p["precision"] is None
        assert p["recall"] is None
        assert p["f1"] is None
        assert 0.0 <= p["rate"] <= 1.0
        assert 0.0 <= p["ci_95"][0] <= p["ci_95"][1] <= 1.0

    _, html_path = write_dashboard(report, tmp_path)
    assert "N/A" in html_path.read_text(encoding="utf-8")


def test_pipeline_result_verdicts_isolated_across_batches():
    sink = IdempotentSink()
    b1 = generate_dataset(4, seed=11)
    b2 = generate_dataset(6, seed=22)
    raw1 = [ev for c in b1 for ev in c.events]
    raw2 = [ev.model_copy(update={"call_id": f"b2-{ev.call_id}"}) for c in b2 for ev in c.events]

    r1 = run_pipeline(raw1, PACK, MODELS, workers=1, sink=sink)
    assert len(r1.verdicts) == 4
    r2 = run_pipeline(raw2, PACK, MODELS, workers=1, sink=sink)
    assert len(r2.verdicts) == 6
    assert len(r1.verdicts) == 4  # r1 snapshot must not mutate when r2 writes to sink
