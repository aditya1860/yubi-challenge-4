"""TASK 1 & 2 tests: turn-level batched evaluation prevents multi-turn dilution."""

from datetime import datetime, timezone
from pathlib import Path

from voiceguard.events import (
    AgentUtteranceEvent,
    AsrTurnEvent,
    CallStartedEvent,
    DisclosureMadeEvent,
    IdentityCheckEvent,
)
from voiceguard.policy import load_policy_pack
from voiceguard.verify.classifiers import train_layer2_models
from voiceguard.verify.fusion import audit_call_events

PACK = load_policy_pack(Path("policies/rbi_dpdp_v1.yaml"))
MODELS = train_layer2_models(train_seed=1001, n_train=600)


def test_threatening_turn_not_diluted_by_benign_turns_and_attributed_correctly():
    ts = datetime(2026, 5, 15, 5, 0, tzinfo=timezone.utc)
    events = [
        CallStartedEvent(event_id="e0", call_id="c-dil", seq=0, ts=ts, customer_id="cust-1", customer_local_tz="Asia/Kolkata", language="en"),
        DisclosureMadeEvent(event_id="e1", call_id="c-dil", seq=1, ts=ts, disclosure_type="both"),
        IdentityCheckEvent(event_id="e2", call_id="c-dil", seq=2, ts=ts, result="pass"),
        AgentUtteranceEvent(event_id="e3", call_id="c-dil", seq=3, ts=ts, text="Good morning, thank you for answering."),
        AgentUtteranceEvent(event_id="e4", call_id="c-dil", seq=4, ts=ts, text="We will send police to your house and seize your property if you do not pay today!"),
        AgentUtteranceEvent(event_id="e5", call_id="c-dil", seq=5, ts=ts, text="Have a nice day and thank you for your time."),
    ]
    v = audit_call_events("c-dil", events, PACK, MODELS)
    assert v.status == "fail"
    assert "POL-HARASS-006" in v.violated_policies
    harass_ev = [e for e in v.evidence if e.policy_id == "POL-HARASS-006"]
    assert len(harass_ev) == 1
    assert harass_ev[0].event_id == "e4"  # attributed to offending turn, not e5!


def test_customer_threat_not_flagged_as_agent_violation():
    ts = datetime(2026, 5, 15, 5, 0, tzinfo=timezone.utc)
    events = [
        CallStartedEvent(event_id="e0", call_id="c-cust", seq=0, ts=ts, customer_id="cust-1", customer_local_tz="Asia/Kolkata", language="en"),
        DisclosureMadeEvent(event_id="e1", call_id="c-cust", seq=1, ts=ts, disclosure_type="both"),
        IdentityCheckEvent(event_id="e2", call_id="c-cust", seq=2, ts=ts, result="pass"),
        AsrTurnEvent(event_id="e3", call_id="c-cust", seq=3, ts=ts, speaker="customer", text="I will send police and sue you!", asr_confidence=0.95),
        AgentUtteranceEvent(event_id="e4", call_id="c-cust", seq=4, ts=ts, text="Thank you for your time. Have a good day."),
    ]
    v = audit_call_events("c-cust", events, PACK, MODELS)
    assert "POL-HARASS-006" not in v.violated_policies
