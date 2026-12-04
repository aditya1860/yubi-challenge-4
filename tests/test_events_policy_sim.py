"""Phase 1 tests: events, quarantine, policy-pack hash, and simulator."""

import random
from pathlib import Path

from voiceguard.events import parse_event
from voiceguard.policy import load_policy_pack
from voiceguard.simulator import FAULT_TYPES, generate_call, generate_dataset


def test_parse_event_quarantines_malformed():
    ev, q = parse_event({"event_type": "unknown_type", "call_id": "c1"})
    assert ev is None
    assert q is not None
    assert q.reason_code == "UNKNOWN_EVENT_TYPE"
    assert q.call_id == "c1"

    ev2, q2 = parse_event(
        {
            "event_type": "call_started",
            "event_id": "e1",
            "call_id": "c2",
            "seq": 0,
            "ts": "2026-05-15T10:00:00Z",
            "customer_id": "cust-1",
            "customer_local_tz": "Invalid/Zone",
            "language": "en",
        }
    )
    assert ev2 is None
    assert q2 is not None
    assert q2.reason_code == "SCHEMA_VALIDATION_ERROR"


def test_policy_pack_hash_changes_on_edit(tmp_path: Path):
    src = Path("policies/rbi_dpdp_v1.yaml")
    p1 = load_policy_pack(src)
    assert len(p1.policies) == 14

    modified = tmp_path / "mod.yaml"
    modified.write_text(src.read_text(encoding="utf-8").replace("start_hour: 8", "start_hour: 9"), encoding="utf-8")
    p2 = load_policy_pack(modified)
    assert p1.pack_hash != p2.pack_hash


def test_simulator_determinism_and_all_faults():
    d1 = generate_dataset(50, seed=123)
    d2 = generate_dataset(50, seed=123)
    assert [c.call_id for c in d1] == [c.call_id for c in d2]
    assert [c.ground_truth_violations for c in d1] == [c.ground_truth_violations for c in d2]

    rng = random.Random(99)
    for idx, fault in enumerate(FAULT_TYPES):
        call = generate_call(rng, idx, inject_fault=fault)
        assert fault in call.ground_truth_violations
