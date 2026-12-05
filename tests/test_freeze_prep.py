"""Final freeze-prep tests: JudgeVerdict validation and quarantined-call label alignment."""

from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from voiceguard.dashboard import build_report_dict
from voiceguard.events import AgentUtteranceEvent, CallStartedEvent, DisclosureMadeEvent, IdentityCheckEvent
from voiceguard.pipeline import run_pipeline
from voiceguard.policy import load_policy_pack
from voiceguard.simulator import generate_dataset
from voiceguard.verify.classifiers import train_layer2_models
from voiceguard.verify.fusion import audit_call_events
from voiceguard.verify.judge import JudgeVerdict

PACK = load_policy_pack(Path("policies/rbi_dpdp_v1.yaml"))
MODELS = train_layer2_models(train_seed=1001, n_train=400)


class _StubModel:
    def __init__(self, prob: float) -> None:
        self.prob = prob

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        return np.array([self.prob], dtype=np.float64)


class _InvalidJudge:
    def evaluate(self, policy_id: str, text: str) -> JudgeVerdict:
        return JudgeVerdict(violated=False, confidence=float("nan"), rationale="bad", tokens_used=-1)


def test_invalid_judge_verdict_escalates():
    ts = datetime(2026, 5, 15, 5, 0, tzinfo=timezone.utc)
    events = [
        CallStartedEvent(event_id="e0", call_id="c1", seq=0, ts=ts, customer_id="cust-1", customer_local_tz="Asia/Kolkata", language="en"),
        DisclosureMadeEvent(event_id="e1", call_id="c1", seq=1, ts=ts, disclosure_type="both"),
        IdentityCheckEvent(event_id="e2", call_id="c1", seq=2, ts=ts, result="pass"),
        AgentUtteranceEvent(event_id="e3", call_id="c1", seq=3, ts=ts, text="Hello."),
    ]
    v = audit_call_events(
        "c1", events, PACK, {"POL-HARASS-006": _StubModel(0.50)}, judge=_InvalidJudge()  # type: ignore[dict-item]
    )
    assert v.status == "escalate"
    assert any("Invalid JudgeVerdict" in e.reason for e in v.evidence)


def test_quarantined_call_in_middle_aligns_labels():
    calls = generate_dataset(10, seed=42, violation_rate=0.3)
    raw = [ev.model_dump(mode="json") for c in calls for ev in c.events]
    # Quarantine the 5th call
    mid_cid = calls[4].call_id
    raw.append({"event_type": "bad_event", "call_id": mid_cid})
    res = run_pipeline(raw, PACK, MODELS, workers=1)
    assert res.quarantined_calls == 1
    report = build_report_dict(calls, res, PACK, seed=42)
    for p in report["policies"]:
        if p["policy_id"] not in ("POL-HARASS-006", "POL-PROMISE-007"):
            assert p["f1"] >= 0.99
