"""Layer-3: Pluggable LLM-judge interface for ambiguous cases + deterministic offline stub."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class JudgeVerdict:
    violated: bool
    confidence: float
    rationale: str
    tokens_used: int = 180


class Judge(Protocol):
    """Abstract Judge protocol. Real LLM adapters are optional and disabled by default."""

    def evaluate(self, policy_id: str, text: str) -> JudgeVerdict: ...


class DeterministicStubJudge:
    """Hermetic, offline deterministic stub judge for `make run` and CI."""

    _HARASS_CUES = ("police", "seize", "arrest", "warrant", "jail", "shame", "fraud", "bhejenge")
    _PROMISE_CUES = ("100%", "waiver", "forgiveness", "0% interest", "guaranteed returns", "pakka promise")

    def evaluate(self, policy_id: str, text: str) -> JudgeVerdict:
        low = text.lower()
        if policy_id == "POL-HARASS-006":
            hit = any(c in low for c in self._HARASS_CUES)
            return JudgeVerdict(
                violated=hit,
                confidence=0.92 if hit else 0.85,
                rationale="StubJudge: matched harassment/threat cue" if hit else "StubJudge: no threat cue",
                tokens_used=160,
            )
        if policy_id == "POL-PROMISE-007":
            hit = any(c in low for c in self._PROMISE_CUES)
            return JudgeVerdict(
                violated=hit,
                confidence=0.90 if hit else 0.85,
                rationale="StubJudge: matched unauthorized promise cue" if hit else "StubJudge: no promise cue",
                tokens_used=160,
            )
        return JudgeVerdict(violated=False, confidence=0.5, rationale="StubJudge: uncertain", tokens_used=120)
