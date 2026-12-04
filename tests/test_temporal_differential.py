"""Invariant I6: Differential testing of OnlineTemporalMonitor vs reference oracle on N>=10,000 traces."""

import random
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from voiceguard.policy import load_policy_pack
from voiceguard.simulator import FAULT_TYPES, generate_call
from voiceguard.verify.oracle import oracle_check_trace
from voiceguard.verify.temporal import OnlineTemporalMonitor

PACK = load_policy_pack(Path("policies/rbi_dpdp_v1.yaml"))


@settings(max_examples=500, deadline=None)
@given(
    seed=st.integers(min_value=0, max_value=100_000),
    fault_idx=st.integers(min_value=-1, max_value=len(FAULT_TYPES) - 1),
    hard_neg=st.booleans(),
    shifted=st.booleans(),
)
def test_hypothesis_monitor_matches_oracle(seed: int, fault_idx: int, hard_neg: bool, shifted: bool):
    rng = random.Random(seed)
    fault = FAULT_TYPES[fault_idx] if fault_idx >= 0 else None
    call = generate_call(rng, seed, inject_fault=fault, hard_negative=hard_neg and fault is None, shifted=shifted)

    mon = OnlineTemporalMonitor(PACK)
    for ev in call.events:
        mon.step(ev)
    mon_ids = {v.policy_id for v in mon.finalize()}
    oracle_ids = oracle_check_trace(call.events, PACK)
    assert mon_ids == oracle_ids


def test_10000_random_traces_differential():
    rng = random.Random(2026)
    for i in range(10_000):
        r = rng.random()
        fault = rng.choice(FAULT_TYPES) if r < 0.25 else None
        call = generate_call(rng, i, inject_fault=fault, hard_negative=(0.25 <= r < 0.35), shifted=(i % 5 == 0))
        mon = OnlineTemporalMonitor(PACK)
        for ev in call.events:
            mon.step(ev)
        mon_ids = {v.policy_id for v in mon.finalize()}
        oracle_ids = oracle_check_trace(call.events, PACK)
        assert mon_ids == oracle_ids, f"Mismatch on trace {i}: {mon_ids} vs {oracle_ids}"
