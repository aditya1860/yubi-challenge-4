"""Three-layer verdict fusion with severity-aware fail-closed S0 semantics."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from voiceguard.events import AgentUtteranceEvent, CallEvent
from voiceguard.policy import PolicyPack
from voiceguard.verify.classifiers import CalibratedContentModel
from voiceguard.verify.judge import DeterministicStubJudge, Judge
from voiceguard.verify.pii import redact_pii, scan_pii
from voiceguard.verify.temporal import OnlineTemporalMonitor


@dataclass(frozen=True)
class EvidenceItem:
    policy_id: str
    severity: str
    layer: Literal["L1_TEMPORAL", "L2_PII", "L2_CLASSIFIER", "L3_JUDGE"]
    event_id: str
    seq: int
    reason: str
    confidence: float = 1.0


@dataclass(frozen=True)
class CallVerdict:
    call_id: str
    policy_pack_hash: str
    status: Literal["pass", "fail", "escalate"]
    violated_policies: tuple[str, ...]
    evidence: tuple[EvidenceItem, ...]
    l3_escalated: bool = False
    l3_tokens: int = 0
    max_severity: str = "NONE"


def audit_call_events(
    call_id: str,
    events: list[CallEvent],
    pack: PolicyPack,
    models: dict[str, CalibratedContentModel],
    judge: Judge | None = None,
    uncertainty_band: tuple[float, float] = (0.25, 0.70),
) -> CallVerdict:
    """Run Layer 1 -> Layer 2 -> Layer 3 (if uncertain) and fuse into a CallVerdict."""
    ordered = sorted(events, key=lambda e: e.seq)
    policy_map = pack.by_id()
    evidence: list[EvidenceItem] = []
    violated: set[str] = set()
    uncertain_s0 = False
    l3_escalated = False
    l3_tokens = 0
    active_judge = judge or DeterministicStubJudge()

    # Layer 1: Temporal monitor
    mon = OnlineTemporalMonitor(pack)
    for ev in ordered:
        mon.step(ev)
    for tv in mon.finalize():
        violated.add(tv.policy_id)
        sev = policy_map[tv.policy_id].severity if tv.policy_id in policy_map else "S1"
        evidence.append(
            EvidenceItem(
                policy_id=tv.policy_id,
                severity=sev,
                layer="L1_TEMPORAL",
                event_id=tv.event_id,
                seq=tv.seq,
                reason=tv.reason,
                confidence=1.0,
            )
        )

    # Layer 2: PII scanner & Content classifiers
    agent_utts = [e for e in ordered if isinstance(e, AgentUtteranceEvent)]
    if "POL-PII-008" in policy_map:
        for utt in agent_utts:
            pii_types = scan_pii(utt.text)
            if pii_types:
                violated.add("POL-PII-008")
                evidence.append(
                    EvidenceItem(
                        policy_id="POL-PII-008",
                        severity=policy_map["POL-PII-008"].severity,
                        layer="L2_PII",
                        event_id=utt.event_id,
                        seq=utt.seq,
                        reason=f"PII detected ({','.join(pii_types)}): {redact_pii(utt.text)}",
                        confidence=1.0,
                    )
                )

    if agent_utts:
        utt_texts = [u.text for u in agent_utts]
        last_utt = agent_utts[-1]
        content_policies = [p for p in pack.policies if p.detection.kind == "content_classifier"]
        for rule in content_policies:
            pid = rule.id
            model = models.get(pid)
            if model is None:
                if rule.severity == "S0":
                    uncertain_s0 = True
                    evidence.append(
                        EvidenceItem(
                            policy_id=pid,
                            severity=rule.severity,
                            layer="L2_CLASSIFIER",
                            event_id=last_utt.event_id,
                            seq=last_utt.seq,
                            reason=f"Missing required classifier for {pid}",
                            confidence=0.0,
                        )
                    )
                continue

            thresh = float(rule.detection.params.get("threshold", 0.65))
            try:
                raw_probs = model.predict_proba(utt_texts)
                probs = [float(x) for x in raw_probs]
                if len(probs) != len(agent_utts):
                    raise ValueError(f"Expected {len(agent_utts)} probabilities, got {len(probs)}")
            except Exception as exc:
                if rule.severity == "S0":
                    uncertain_s0 = True
                    evidence.append(
                        EvidenceItem(
                            policy_id=pid,
                            severity=rule.severity,
                            layer="L2_CLASSIFIER",
                            event_id=last_utt.event_id,
                            seq=last_utt.seq,
                            reason=f"Classifier error: {exc}",
                            confidence=0.0,
                        )
                    )
                continue

            if any(not (math.isfinite(p) and 0.0 <= p <= 1.0) for p in probs):
                if rule.severity == "S0":
                    uncertain_s0 = True
                    evidence.append(
                        EvidenceItem(
                            policy_id=pid,
                            severity=rule.severity,
                            layer="L2_CLASSIFIER",
                            event_id=last_utt.event_id,
                            seq=last_utt.seq,
                            reason="Invalid classifier probability in turn batch",
                            confidence=0.0,
                        )
                    )
                continue

            best_idx = max(range(len(probs)), key=lambda i: probs[i])
            prob = probs[best_idx]
            target_utt = agent_utts[best_idx]

            lo, _ = uncertainty_band
            if prob >= thresh:
                # Non-overlapping precedence: prob >= threshold is a violation; never overridden to PASS by stub judge
                violated.add(pid)
                evidence.append(
                    EvidenceItem(
                        policy_id=pid,
                        severity=rule.severity,
                        layer="L2_CLASSIFIER",
                        event_id=target_utt.event_id,
                        seq=target_utt.seq,
                        reason=f"Classifier prob={prob:.3f} >= {thresh:.2f}",
                        confidence=prob,
                    )
                )
            elif lo <= prob < thresh:
                l3_escalated = True
                try:
                    jv = active_judge.evaluate(pid, redact_pii(target_utt.text))
                    if not (
                        isinstance(jv.violated, bool)
                        and isinstance(jv.tokens_used, int)
                        and jv.tokens_used >= 0
                        and math.isfinite(jv.confidence)
                        and 0.0 <= jv.confidence <= 1.0
                    ):
                        if rule.severity == "S0":
                            uncertain_s0 = True
                            evidence.append(
                                EvidenceItem(
                                    policy_id=pid,
                                    severity=rule.severity,
                                    layer="L3_JUDGE",
                                    event_id=target_utt.event_id,
                                    seq=target_utt.seq,
                                    reason="Invalid JudgeVerdict response",
                                    confidence=0.0,
                                )
                            )
                        continue
                    l3_tokens += jv.tokens_used
                    if jv.violated:
                        violated.add(pid)
                        evidence.append(
                            EvidenceItem(
                                policy_id=pid,
                                severity=rule.severity,
                                layer="L3_JUDGE",
                                event_id=target_utt.event_id,
                                seq=target_utt.seq,
                                reason=jv.rationale,
                                confidence=jv.confidence,
                            )
                        )
                    elif rule.severity == "S0":
                        # Ambiguous S0 case cannot silently PASS even if stub judge disagrees
                        uncertain_s0 = True
                except Exception:
                    if rule.severity == "S0":
                        uncertain_s0 = True

    # Determine max severity & fail-closed S0 status
    sev_order = {"S0": 0, "S1": 1, "S2": 2, "S3": 3}
    max_sev = "NONE"
    if violated:
        max_sev = min((policy_map[p].severity for p in violated if p in policy_map), key=lambda s: sev_order[s])

    if max_sev == "S0":
        status: Literal["pass", "fail", "escalate"] = "fail"
    elif uncertain_s0:
        status = "escalate"
    elif violated:
        status = "fail"
    else:
        status = "pass"

    return CallVerdict(
        call_id=call_id,
        policy_pack_hash=pack.pack_hash,
        status=status,
        violated_policies=tuple(sorted(violated)),
        evidence=tuple(evidence),
        l3_escalated=l3_escalated,
        l3_tokens=l3_tokens,
        max_severity=max_sev,
    )
