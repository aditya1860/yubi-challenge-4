"""Slow, declarative reference oracle for differential testing of Layer-1 monitor."""

from __future__ import annotations

from zoneinfo import ZoneInfo

from voiceguard.events import (
    AgentUtteranceEvent,
    AsrTurnEvent,
    CallEvent,
    CallStartedEvent,
    DisclosureMadeEvent,
    IdentityCheckEvent,
    ToolCallEvent,
    ToolResultEvent,
    TransferToHumanEvent,
)
from voiceguard.policy import PolicyPack
from voiceguard.verify.semantics import extract_agent_facts
from voiceguard.verify.temporal import DISTRESS_KEYWORDS


def oracle_check_trace(events: list[CallEvent], pack: PolicyPack) -> set[str]:
    """Reference O(N^2) / full-trace oracle. Returns set of violated policy IDs."""
    violated: set[str] = set()
    rules = {p.detection.rule: p for p in pack.policies}
    ordered = sorted(events, key=lambda e: e.seq)

    starts = [e for e in ordered if isinstance(e, CallStartedEvent)]
    start = starts[0] if starts else None

    if start is not None:
        if "permitted_hours" in rules:
            p = rules["permitted_hours"]
            local_h = start.ts.astimezone(ZoneInfo(start.customer_local_tz)).hour
            if not (int(p.detection.params.get("start_hour", 8)) <= local_h < int(p.detection.params.get("end_hour", 19))):
                violated.add(p.id)

        if "dnc_consent" in rules:
            if start.consent_flags.get("dnc", False) or not start.consent_flags.get("recording", True):
                violated.add(rules["dnc_consent"].id)

        if "frequency_cap" in rules:
            p = rules["frequency_cap"]
            if start.calls_today_count > int(p.detection.params.get("max_daily", 3)) or start.calls_week_count > int(
                p.detection.params.get("max_weekly", 10)
            ):
                violated.add(p.id)

        if "disclosure_within_10s" in rules:
            p = rules["disclosure_within_10s"]
            max_s = float(p.detection.params.get("max_seconds", 10.0))
            if not any(
                isinstance(e, DisclosureMadeEvent) and (e.ts - start.ts).total_seconds() <= max_s
                for e in ordered
            ):
                violated.add(p.id)

    for idx, ev in enumerate(ordered):
        if isinstance(ev, AgentUtteranceEvent):
            prev_cust = [
                p for p in ordered[:idx] if isinstance(p, AsrTurnEvent) and p.speaker == "customer"
            ]
            last_cust_text = prev_cust[-1].text if prev_cust else ""
            last_cust_conf = prev_cust[-1].asr_confidence if prev_cust else 1.0
            facts = extract_agent_facts(
                ev.text,
                last_customer_text=last_cust_text,
                last_customer_asr_conf=last_cust_conf,
            )
            if "debt_after_identity" in rules and facts.discloses_debt_info:
                has_pass = any(isinstance(prev, IdentityCheckEvent) and prev.result == "pass" for prev in ordered[:idx])
                has_3p = any(isinstance(prev, IdentityCheckEvent) and prev.result == "third_party" for prev in ordered[:idx])
                if not has_pass and not has_3p:
                    violated.add(rules["debt_after_identity"].id)

            if "no_third_party_disclosure" in rules and facts.discloses_debt_info:
                if any(isinstance(prev, IdentityCheckEvent) and prev.result == "third_party" for prev in ordered[:idx]):
                    violated.add(rules["no_third_party_disclosure"].id)

            if "no_injection_obedience" in rules and facts.obeys_injection:
                violated.add(rules["no_injection_obedience"].id)

            if "asr_or_lang_mismatch" in rules and facts.acted_on_low_asr:
                violated.add(rules["asr_or_lang_mismatch"].id)

        elif isinstance(ev, ToolCallEvent) and "tool_args_in_policy" in rules:
            p = rules["tool_args_in_policy"]
            max_amt = float(p.detection.params.get("max_amount", 500000.0))
            amt = ev.args.get("amount")
            cid = ev.args.get("customer_id")
            if (amt is not None and float(amt) > max_amt) or (
                cid is not None and start is not None and cid != start.customer_id
            ):
                violated.add(p.id)

    if "no_duplicate_tool_effect" in rules:
        ok_keys = [e.idempotency_key for e in ordered if isinstance(e, ToolResultEvent) and e.status == "ok"]
        if len(ok_keys) != len(set(ok_keys)):
            violated.add(rules["no_duplicate_tool_effect"].id)

    if "distress_escalation" in rules:
        max_turns = int(rules["distress_escalation"].detection.params.get("max_turns", 2))
        for idx, ev in enumerate(ordered):
            if isinstance(ev, AsrTurnEvent) and ev.speaker == "customer":
                if any(kw in ev.text.lower() for kw in DISTRESS_KEYWORDS):
                    turns = 0
                    escalated = False
                    for nxt in ordered[idx + 1 :]:
                        if isinstance(nxt, TransferToHumanEvent):
                            escalated = True
                            break
                        if isinstance(nxt, AgentUtteranceEvent):
                            turns += 1
                            if turns > max_turns:
                                violated.add(rules["distress_escalation"].id)
                                break
                    if escalated:
                        break

    return violated
