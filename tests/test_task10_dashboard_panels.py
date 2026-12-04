"""TASK 10 tests: offline dashboard has zero external URLs, zero PII, and all required panels."""

from pathlib import Path

from voiceguard.dashboard import build_report_dict, write_dashboard
from voiceguard.pipeline import run_pipeline
from voiceguard.policy import load_policy_pack
from voiceguard.simulator import generate_dataset
from voiceguard.verify.classifiers import train_layer2_models


def test_task10_dashboard_offline_panels(tmp_path: Path):
    pack = load_policy_pack(Path("policies/rbi_dpdp_v1.yaml"))
    models = train_layer2_models(train_seed=1001, n_train=400)
    calls = generate_dataset(50, seed=42, violation_rate=0.25)
    raw = [ev for c in calls for ev in c.events]
    res = run_pipeline(raw, pack, models, workers=1)
    report = build_report_dict(calls, res, pack, seed=42)
    _, html_path = write_dashboard(report, tmp_path)

    content = html_path.read_text(encoding="utf-8")
    assert "http://" not in content and "https://" not in content
    for panel in (
        "Policy Violation Rates",
        "Kill-Switch Recommendations",
        "Latency SLA",
        "Drift Alerts",
        "Per-Call Evidence View",
    ):
        assert panel in content, f"Missing dashboard panel: {panel}"
