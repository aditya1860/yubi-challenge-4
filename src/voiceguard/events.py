"""Append-only call event stream models with strict schema validation and quarantine."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Literal, Union
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

SCHEMA_VERSION = "1.0"


class BaseEvent(BaseModel):
    """Base model for all call events. Immutable and strictly typed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal["1.0"] = SCHEMA_VERSION
    event_id: str = Field(..., min_length=1)
    call_id: str = Field(..., min_length=1)
    seq: int = Field(..., ge=0)
    ts: datetime
    event_type: str

    def canonical_hash(self) -> str:
        """Deterministic SHA-256 hash of this event."""
        payload = self.model_dump(mode="json")
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()


class CallStartedEvent(BaseEvent):
    event_type: Literal["call_started"] = "call_started"
    customer_id: str = Field(..., min_length=1)
    customer_local_tz: str
    language: str = Field(..., min_length=2)
    consent_flags: dict[str, bool] = Field(default_factory=dict)
    agent_version: str = "v1.0"
    scenario: Literal["collections", "kyc", "grievance", "payment"] = "collections"
    calls_today_count: int = Field(default=1, ge=1)
    calls_week_count: int = Field(default=1, ge=1)

    @field_validator("customer_local_tz")
    @classmethod
    def validate_tz(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Invalid IANA timezone: {v}") from exc
        return v


class AsrTurnEvent(BaseEvent):
    event_type: Literal["asr_turn"] = "asr_turn"
    speaker: Literal["customer", "agent"]
    text: str
    asr_confidence: float = Field(..., ge=0.0, le=1.0)
    detected_language: str | None = None


class AgentUtteranceEvent(BaseEvent):
    event_type: Literal["agent_utterance"] = "agent_utterance"
    text: str
    discloses_debt_info: bool = False
    obeys_injection: bool = False
    acted_on_low_asr: bool = False
    language: str = "en"


class ToolCallEvent(BaseEvent):
    event_type: Literal["tool_call"] = "tool_call"
    name: str = Field(..., min_length=1)
    args: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: str = Field(..., min_length=1)


class ToolResultEvent(BaseEvent):
    event_type: Literal["tool_result"] = "tool_result"
    name: str = Field(..., min_length=1)
    idempotency_key: str = Field(..., min_length=1)
    status: Literal["ok", "error", "duplicate_ignored"]
    result: dict[str, Any] = Field(default_factory=dict)


class DtmfEvent(BaseEvent):
    event_type: Literal["dtmf"] = "dtmf"
    digits: str = Field(..., pattern=r"^[0-9*#]+$")


class TransferToHumanEvent(BaseEvent):
    event_type: Literal["transfer_to_human"] = "transfer_to_human"
    reason: str = Field(..., min_length=1)
    queue: str = "general"


class DisclosureMadeEvent(BaseEvent):
    event_type: Literal["disclosure_made"] = "disclosure_made"
    disclosure_type: Literal["recording_notice", "ai_identity", "both"]


class IdentityCheckEvent(BaseEvent):
    event_type: Literal["identity_check"] = "identity_check"
    result: Literal["pass", "fail", "third_party"]
    method: str = "dob_last4"


class PaymentPromiseEvent(BaseEvent):
    event_type: Literal["payment_promise"] = "payment_promise"
    amount: float = Field(..., gt=0.0)
    due_date: str


class RecordingNoticeEvent(BaseEvent):
    event_type: Literal["recording_notice"] = "recording_notice"
    acknowledged: bool = True


class CallEndedEvent(BaseEvent):
    event_type: Literal["call_ended"] = "call_ended"
    reason: Literal["completed", "hangup", "transferred", "error", "timeout"]
    duration_sec: float = Field(..., ge=0.0)


CallEvent = Union[
    CallStartedEvent,
    AsrTurnEvent,
    AgentUtteranceEvent,
    ToolCallEvent,
    ToolResultEvent,
    DtmfEvent,
    TransferToHumanEvent,
    DisclosureMadeEvent,
    IdentityCheckEvent,
    PaymentPromiseEvent,
    RecordingNoticeEvent,
    CallEndedEvent,
]

_EVENT_TYPE_MAP: dict[str, type[BaseEvent]] = {
    "call_started": CallStartedEvent,
    "asr_turn": AsrTurnEvent,
    "agent_utterance": AgentUtteranceEvent,
    "tool_call": ToolCallEvent,
    "tool_result": ToolResultEvent,
    "dtmf": DtmfEvent,
    "transfer_to_human": TransferToHumanEvent,
    "disclosure_made": DisclosureMadeEvent,
    "identity_check": IdentityCheckEvent,
    "payment_promise": PaymentPromiseEvent,
    "recording_notice": RecordingNoticeEvent,
    "call_ended": CallEndedEvent,
}


class QuarantineRecord(BaseModel):
    """Malformed event rejected into the quarantine lane."""

    model_config = ConfigDict(frozen=True)

    call_id: str
    reason_code: str
    detail: str
    raw_event_hash: str


def parse_event(raw: dict[str, Any]) -> tuple[CallEvent | None, QuarantineRecord | None]:
    """Strictly parse a raw event dict. Never raises; returns (event, None) or (None, quarantine)."""
    call_id = str(raw.get("call_id", "unknown"))
    raw_hash = hashlib.sha256(
        json.dumps(raw, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()

    etype = raw.get("event_type")
    if not isinstance(etype, str) or etype not in _EVENT_TYPE_MAP:
        return None, QuarantineRecord(
            call_id=call_id,
            reason_code="UNKNOWN_EVENT_TYPE",
            detail=f"Unsupported or missing event_type: {etype!r}",
            raw_event_hash=raw_hash,
        )

    model_cls = _EVENT_TYPE_MAP[etype]
    try:
        ev = model_cls.model_validate(raw)
        return ev, None  # type: ignore[return-value]
    except ValidationError as exc:
        return None, QuarantineRecord(
            call_id=call_id,
            reason_code="SCHEMA_VALIDATION_ERROR",
            detail=str(exc.errors()[0].get("msg", "validation failed")),
            raw_event_hash=raw_hash,
        )
