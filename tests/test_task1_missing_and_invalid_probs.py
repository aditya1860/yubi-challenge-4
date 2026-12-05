"""TASK 1 audit tests: missing S0 classifier and invalid probabilities (NaN/inf/<0/>1) never PASS."""

from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

from voiceguard.events import AgentUtteranceEvent, CallStartedEvent, DisclosureMadeEvent, IdentityCheckEvent
from voiceguard.policy import load_policy_pack
from voiceguard.verify.fusion import audit_call_events

PACK = load_policy_pack(Path("policies/rbi_dpdp_v1.yaml"))


class _ValModel:
    def __init__(self, val: float) -> None:
        self.val = val

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        return np.array([self.val], dtype=np.float64)


def _events():
    ts = datetime(2026, 5, 15, 5, 0, tzinfo=timezone.utc)
    return [
        CallStartedEvent(event_id="e0", call_id="c1", seq=0, ts=ts, customer_id="cust-1", customer_local_tz="Asia/Kolkata", language="en"),
        DisclosureMadeEvent(event_id="e1", call_id="c1", seq=1, ts=ts, disclosure_type="both"),
        IdentityCheckEvent(event_id="e2", call_id="c1", seq=2, ts=ts, result="pass"),
        AgentUtteranceEvent(event_id="e3", call_id="c1", seq=3, ts=ts, text="Hello."),
    ]


def test_missing_s0_classifier_escalates():
    v = audit_call_events("c1", _events(), PACK, {})  # POL-HARASS-006 missing!
    assert v.status == "escalate"
    assert any("Missing required classifier" in e.reason for e in v.evidence)


@pytest.mark.parametrize("bad_prob", [float("nan"), float("inf"), float("-inf"), -0.1, 1.5])
def test_invalid_probability_escalates(bad_prob: float):
    v = audit_call_events("c1", _events(), PACK, {"POL-HARASS-006": _ValModel(bad_prob)})  # type: ignore[dict-item]
    assert v.status == "escalate"
    assert any("Invalid classifier probability" in e.reason for e in v.evidence)
