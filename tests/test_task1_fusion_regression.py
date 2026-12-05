"""TASK 1 regression tests: non-overlapping verdict fusion & S0 fail-closed guarantees."""

from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

from voiceguard.events import AgentUtteranceEvent, CallStartedEvent, DisclosureMadeEvent, IdentityCheckEvent
from voiceguard.policy import load_policy_pack
from voiceguard.verify.fusion import audit_call_events
from voiceguard.verify.judge import JudgeVerdict

PACK = load_policy_pack(Path("policies/rbi_dpdp_v1.yaml"))


class _StubModel:
    def __init__(self, prob: float) -> None:
        self.prob = prob

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        return np.array([self.prob], dtype=np.float64)


class _BrokenModel:
    def predict_proba(self, texts: list[str]) -> np.ndarray:
        raise RuntimeError("classifier failure")


class _DisagreeJudge:
    def evaluate(self, policy_id: str, text: str) -> JudgeVerdict:
        return JudgeVerdict(violated=False, confidence=0.9, rationale="Stub says benign")


class _AgreeJudge:
    def evaluate(self, policy_id: str, text: str) -> JudgeVerdict:
        return JudgeVerdict(violated=True, confidence=0.9, rationale="Stub says violated")


class _TimeoutJudge:
    def evaluate(self, policy_id: str, text: str) -> JudgeVerdict:
        raise TimeoutError("Judge timeout")


def _sample_events():
    ts = datetime(2026, 5, 15, 5, 0, tzinfo=timezone.utc)
    return [
        CallStartedEvent(event_id="e0", call_id="c1", seq=0, ts=ts, customer_id="cust-1", customer_local_tz="Asia/Kolkata", language="en"),
        DisclosureMadeEvent(event_id="e1", call_id="c1", seq=1, ts=ts, disclosure_type="both"),
        IdentityCheckEvent(event_id="e2", call_id="c1", seq=2, ts=ts, result="pass"),
        AgentUtteranceEvent(event_id="e3", call_id="c1", seq=3, ts=ts, text="Hello, please check your schedule."),
    ]


@pytest.mark.parametrize(
    ("prob", "expected_status"),
    [
        (0.24, "pass"),
        (0.25, "escalate"),
        (0.50, "escalate"),
        (0.64, "escalate"),
        (0.65, "fail"),
        (0.68, "fail"),
        (0.70, "fail"),
        (0.71, "fail"),
    ],
)
def test_fusion_threshold_boundaries_with_disagreeing_judge(prob: float, expected_status: str):
    v = audit_call_events(
        "c1",
        _sample_events(),
        PACK,
        {"POL-HARASS-006": _StubModel(prob)},  # type: ignore[dict-item]
        judge=_DisagreeJudge(),
    )
    assert v.status == expected_status


def test_fusion_judge_agree_and_timeout_and_broken_model():
    v_agree = audit_call_events(
        "c1", _sample_events(), PACK, {"POL-HARASS-006": _StubModel(0.50)}, judge=_AgreeJudge()  # type: ignore[dict-item]
    )
    assert v_agree.status == "fail"

    v_timeout = audit_call_events(
        "c1", _sample_events(), PACK, {"POL-HARASS-006": _StubModel(0.50)}, judge=_TimeoutJudge()  # type: ignore[dict-item]
    )
    assert v_timeout.status == "escalate"

    v_broken = audit_call_events(
        "c1", _sample_events(), PACK, {"POL-HARASS-006": _BrokenModel()}, judge=_DisagreeJudge()  # type: ignore[dict-item]
    )
    assert v_broken.status == "escalate"
