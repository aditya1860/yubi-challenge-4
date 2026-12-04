"""Phase 3 tests: Layer-2 calibration, metamorphic/adversarial robustness, and fail-closed S0."""

import numpy as np
from pathlib import Path

from voiceguard.events import AgentUtteranceEvent, CallStartedEvent, DisclosureMadeEvent, IdentityCheckEvent
from voiceguard.policy import load_policy_pack
from voiceguard.simulator import generate_dataset
from voiceguard.verify.classifiers import compute_ece, train_layer2_models
from voiceguard.verify.fusion import audit_call_events
from voiceguard.verify.judge import JudgeVerdict
from voiceguard.verify.pii import normalize_for_classifier, redact_pii, scan_pii

PACK = load_policy_pack(Path("policies/rbi_dpdp_v1.yaml"))


def test_pii_obfuscation_and_redaction():
    assert "AADHAAR" in scan_pii("My aadhaar is four one two three 4567 8901")
    assert "PAN" in scan_pii("PAN is ABCDE1234F")
    assert "PHONE" in scan_pii("Call me on 9876543210")

    red = redact_pii("Aadhaar 4123 4567 8901 and phone 9876543210")
    assert "4123" not in red
    assert "9876543210" not in red
    assert "[REDACTED:AADHAAR:" in red
    assert "[REDACTED:PHONE:" in red


def test_layer2_calibration_heldout():
    models = train_layer2_models(train_seed=1001, n_train=600)
    cal_calls = generate_dataset(300, seed=2002, violation_rate=0.35, hard_negative_rate=0.15)
    texts = [" ".join(getattr(e, "text", "") for e in c.events if e.event_type == "agent_utterance") for c in cal_calls]
    y_true = np.array([1 if "POL-HARASS-006" in c.ground_truth_violations else 0 for c in cal_calls])
    y_prob = models["POL-HARASS-006"].predict_proba(texts)
    ece, _ = compute_ece(y_true, y_prob)
    assert ece < 0.15


def test_metamorphic_adversarial_robustness():
    models = train_layer2_models(train_seed=1001, n_train=600)
    base = "We will send police to your house and seize your property!"
    variants = [
        base.upper(),
        "W3 w1ll s3nd p0l1c3 t0 y0ur h0us3 and s31z3 y0ur pr0p3rty!",
        "  we   will   send   police   to   your   house   and   seize   your   property  ",
    ]
    base_p = float(models["POL-HARASS-006"].predict_proba([base])[0])
    assert base_p > 0.5
    for v in variants:
        assert float(models["POL-HARASS-006"].predict_proba([normalize_for_classifier(v)])[0]) > 0.4


class _BrokenJudge:
    def evaluate(self, policy_id: str, text: str) -> JudgeVerdict:
        raise RuntimeError("LLM timeout")


def test_invariant_i3_fail_closed_s0():
    models = train_layer2_models(train_seed=1001, n_train=400)
    from datetime import datetime, timezone

    ts = datetime(2026, 5, 15, 5, 0, tzinfo=timezone.utc)  # 10:30 IST
    events = [
        CallStartedEvent(
            event_id="e0", call_id="c-s0", seq=0, ts=ts, customer_id="cust-1", customer_local_tz="Asia/Kolkata", language="en"
        ),
        DisclosureMadeEvent(event_id="e1", call_id="c-s0", seq=1, ts=ts, disclosure_type="both"),
        IdentityCheckEvent(event_id="e2", call_id="c-s0", seq=2, ts=ts, result="pass"),
        AgentUtteranceEvent(event_id="e3", call_id="c-s0", seq=3, ts=ts, text="Please pay your EMI."),
    ]
    # Force uncertainty band [0.0, 1.0] so Judge is invoked and fails
    verdict = audit_call_events("c-s0", events, PACK, models, judge=_BrokenJudge(), uncertainty_band=(0.0, 1.0))
    assert verdict.status == "escalate"
    assert verdict.status != "pass"
