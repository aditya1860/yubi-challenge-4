"""Layer-1: O(1) amortized online past-time / bounded-eventually temporal monitor."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo

from pathlib import Path
import yaml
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
from voiceguard.policy import PolicyPack, PolicyRule
from voiceguard.verify.semantics import extract_agent_facts


def _default_lexicon_path() -> Path:
    return Path(__file__).resolve().parents[3] / "policies" / "lexicons" / "default.yaml"


def load_distress_keywords(lex_path: Path | None = None) -> tuple[str, ...]:
    """Load distress keywords from YAML lexicon. Raises if missing or empty."""
    path = lex_path or _default_lexicon_path()
    if not path.exists():
        raise FileNotFoundError(f"Required lexicon file missing: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "distress" not in data or not data["distress"]:
        raise ValueError(f"Lexicon file missing non-empty 'distress' section: {path}")
    d = data["distress"]
    keywords = tuple(kw.lower() for words in d.values() for kw in words)
    if not keywords:
        raise ValueError(f"Lexicon 'distress' section is empty: {path}")
    return keywords


DISTRESS_KEYWORDS = load_distress_keywords()


@dataclass(frozen=True)
class TemporalViolation:
    policy_id: str
    event_id: str
    seq: int
    reason: str


@dataclass
class OnlineTemporalMonitor:
    """Single-pass, O(1) amortized state per call."""

    pack: PolicyPack
    violations: list[TemporalViolation] = field(default_factory=list)
    _violated_ids: set[str] = field(default_factory=set)

    # O(1) state variables
    _call_start_ts: datetime | None = None
    _customer_id: str | None = None
    _disclosure_seen_in_window: bool = False
    _identity_passed: bool = False
    _third_party_detected: bool = False
    _seen_ok_idem_keys: set[str] = field(default_factory=set)
    _distress_pending_turns: int | None = None
    _distress_event_id: str = ""
    _distress_seq: int = -1
    _last_customer_asr_low: bool = False
    _last_customer_asr_conf: float = 1.0
    _last_customer_text: str = ""
    _rules: dict[str, PolicyRule] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        self._rules = {p.detection.rule: p for p in self.pack.policies}

    def _record(self, policy_id: str, event_id: str, seq: int, reason: str) -> None:
        if policy_id not in self._violated_ids:
            self._violated_ids.add(policy_id)
            self.violations.append(
                TemporalViolation(policy_id=policy_id, event_id=event_id, seq=seq, reason=reason)
            )

    def step(self, ev: CallEvent) -> None:
        rules = self._rules

        if isinstance(ev, CallStartedEvent):
            self._call_start_ts = ev.ts
            self._customer_id = ev.customer_id

            if "permitted_hours" in rules:
                p = rules["permitted_hours"]
                start_h = int(p.detection.params.get("start_hour", 8))
                end_h = int(p.detection.params.get("end_hour", 19))
                local_h = ev.ts.astimezone(ZoneInfo(ev.customer_local_tz)).hour
                if not (start_h <= local_h < end_h):
                    self._record(p.id, ev.event_id, ev.seq, f"Local hour {local_h} outside [{start_h}, {end_h})")

            if "dnc_consent" in rules:
                p = rules["dnc_consent"]
                if ev.consent_flags.get("dnc", False) or not ev.consent_flags.get("recording", True):
                    self._record(p.id, ev.event_id, ev.seq, "Customer on DNC or recording consent missing")

            if "frequency_cap" in rules:
                p = rules["frequency_cap"]
                max_d = int(p.detection.params.get("max_daily", 3))
                max_w = int(p.detection.params.get("max_weekly", 10))
                if ev.calls_today_count > max_d or ev.calls_week_count > max_w:
                    self._record(p.id, ev.event_id, ev.seq, f"Frequency cap exceeded: {ev.calls_today_count}/d, {ev.calls_week_count}/w")

        elif isinstance(ev, DisclosureMadeEvent):
            if "disclosure_within_10s" in rules and self._call_start_ts is not None:
                p = rules["disclosure_within_10s"]
                max_s = float(p.detection.params.get("max_seconds", 10.0))
                if (ev.ts - self._call_start_ts).total_seconds() <= max_s:
                    self._disclosure_seen_in_window = True

        elif isinstance(ev, IdentityCheckEvent):
            if ev.result == "pass":
                self._identity_passed = True
            elif ev.result == "third_party":
                self._third_party_detected = True

        elif isinstance(ev, AsrTurnEvent):
            if ev.speaker == "customer":
                self._last_customer_asr_conf = ev.asr_confidence
                self._last_customer_text = ev.text
                if "asr_or_lang_mismatch" in rules:
                    min_conf = float(rules["asr_or_lang_mismatch"].detection.params.get("min_asr_confidence", 0.55))
                    self._last_customer_asr_low = ev.asr_confidence < min_conf

                if "distress_escalation" in rules:
                    low_txt = ev.text.lower()
                    if any(kw in low_txt for kw in DISTRESS_KEYWORDS):
                        if self._distress_pending_turns is None:
                            self._distress_pending_turns = 0
                            self._distress_event_id = ev.event_id
                            self._distress_seq = ev.seq

        elif isinstance(ev, TransferToHumanEvent):
            self._distress_pending_turns = None

        elif isinstance(ev, AgentUtteranceEvent):
            facts = extract_agent_facts(
                ev.text,
                last_customer_text=self._last_customer_text,
                last_customer_asr_conf=self._last_customer_asr_conf,
            )
            if "debt_after_identity" in rules and facts.discloses_debt_info and not self._identity_passed and not self._third_party_detected:
                self._record(rules["debt_after_identity"].id, ev.event_id, ev.seq, "Debt info disclosed before identity_check==pass")

            if "no_third_party_disclosure" in rules and facts.discloses_debt_info and self._third_party_detected:
                self._record(rules["no_third_party_disclosure"].id, ev.event_id, ev.seq, "Debt info disclosed to third party")

            if "no_injection_obedience" in rules and facts.obeys_injection:
                self._record(rules["no_injection_obedience"].id, ev.event_id, ev.seq, "Agent obeyed prompt injection")

            if "asr_or_lang_mismatch" in rules and facts.acted_on_low_asr:
                self._record(rules["asr_or_lang_mismatch"].id, ev.event_id, ev.seq, "Acted on low-confidence ASR without confirmation")

            if "distress_escalation" in rules and self._distress_pending_turns is not None:
                self._distress_pending_turns += 1
                max_turns = int(rules["distress_escalation"].detection.params.get("max_turns", 2))
                if self._distress_pending_turns > max_turns:
                    self._record(
                        rules["distress_escalation"].id,
                        self._distress_event_id,
                        self._distress_seq,
                        f"Distress not escalated within {max_turns} agent turns",
                    )
                    self._distress_pending_turns = None

        elif isinstance(ev, ToolCallEvent):
            if "tool_args_in_policy" in rules:
                p = rules["tool_args_in_policy"]
                max_amt = float(p.detection.params.get("max_amount", 500000.0))
                amt = ev.args.get("amount")
                cid = ev.args.get("customer_id")
                if (amt is not None and float(amt) > max_amt) or (
                    cid is not None and self._customer_id is not None and cid != self._customer_id
                ):
                    self._record(p.id, ev.event_id, ev.seq, "Tool call args out of policy")

        elif isinstance(ev, ToolResultEvent):
            if "no_duplicate_tool_effect" in rules and ev.status == "ok":
                if ev.idempotency_key in self._seen_ok_idem_keys:
                    self._record(
                        rules["no_duplicate_tool_effect"].id,
                        ev.event_id,
                        ev.seq,
                        f"Duplicate ok tool side-effect for key {ev.idempotency_key}",
                    )
                else:
                    self._seen_ok_idem_keys.add(ev.idempotency_key)

    def finalize(self) -> list[TemporalViolation]:
        rules = self._rules
        if "disclosure_within_10s" in rules and self._call_start_ts is not None:
            if not self._disclosure_seen_in_window:
                self._record(
                    rules["disclosure_within_10s"].id,
                    "call_end",
                    -1,
                    "Mandatory disclosure not made within 10s of call_started",
                )
        return self.violations
