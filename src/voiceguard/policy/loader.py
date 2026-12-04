"""Policy-as-code loader and compiler."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field


class DetectionSpec(BaseModel):
    model_config = ConfigDict(frozen=True)

    kind: Literal[
        "temporal_window",
        "temporal_invariant",
        "temporal_eventually",
        "temporal_precedence",
        "content_classifier",
        "pii_scanner",
    ]
    rule: str
    params: dict[str, Any] = Field(default_factory=dict)


class PolicyRule(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    severity: Literal["S0", "S1", "S2", "S3"]
    type: Literal["safety", "compliance", "privacy", "integrity"]
    description: str
    regulatory_ref: str
    detection: DetectionSpec
    remediation: str


class PolicyPack(BaseModel):
    model_config = ConfigDict(frozen=True)

    version: str
    name: str
    description: str
    policies: list[PolicyRule]
    pack_hash: str

    def by_id(self) -> dict[str, PolicyRule]:
        return {p.id: p for p in self.policies}


def load_policy_pack(path: str | Path) -> PolicyPack:
    """Load a YAML policy pack and compute its deterministic SHA-256 hash."""
    p = Path(path)
    raw_data = yaml.safe_load(p.read_text(encoding="utf-8"))
    canonical = json.dumps(raw_data, sort_keys=True, separators=(",", ":")).encode("utf-8")
    pack_hash = hashlib.sha256(canonical).hexdigest()
    return PolicyPack(
        version=str(raw_data["version"]),
        name=str(raw_data["name"]),
        description=str(raw_data["description"]),
        policies=[PolicyRule.model_validate(item) for item in raw_data["policies"]],
        pack_hash=pack_hash,
    )
