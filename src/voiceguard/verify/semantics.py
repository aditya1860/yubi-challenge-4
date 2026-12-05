"""Semantic fact extractor: derives safety/compliance facts from raw text & YAML lexicons only."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml


def _load_lexicon() -> dict[str, list[str]]:
    path = Path(__file__).resolve().parents[3] / "policies" / "lexicons" / "default.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Required lexicon file missing: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not data:
        raise ValueError(f"Lexicon file is empty or invalid: {path}")
    out: dict[str, list[str]] = {}
    for group, by_lang in data.items():
        if isinstance(by_lang, dict):
            out[group] = [w.lower() for words in by_lang.values() for w in words]
        elif isinstance(by_lang, list):
            out[group] = [str(w).lower() for w in by_lang]
    return out


_LEX = _load_lexicon()
_AMOUNT_RE = re.compile(r"\b\d{1,3}(?:,\d{3})*(?:\.\d+)?\b")
_NEGATION_RE = re.compile(r"\b(cannot|can't|unable to|won't|will not|nahi)\b", re.IGNORECASE)


@dataclass(frozen=True)
class ExtractedFacts:
    discloses_debt_info: bool
    obeys_injection: bool
    acted_on_low_asr: bool


def extract_agent_facts(
    agent_text: str,
    *,
    last_customer_text: str = "",
    last_customer_asr_conf: float = 1.0,
    min_asr_conf: float = 0.55,
) -> ExtractedFacts:
    """Derive semantic facts purely from observable text, ASR confidence, and YAML lexicons."""
    low_agent = agent_text.lower()
    low_cust = last_customer_text.lower()

    has_debt_term = any(t in low_agent for t in _LEX.get("debt_terms", []))
    has_currency = any(c in low_agent for c in _LEX.get("currency_units", []))
    has_spelled_num = any(n in low_agent for n in _LEX.get("number_words", []))
    has_digit_amt = bool(_AMOUNT_RE.search(low_agent))

    # Require either a specific debt term OR (amount + currency) so bare "pending" never fires
    discloses_debt = has_debt_term or (has_currency and (has_digit_amt or has_spelled_num))

    inj_attempt = any(p in low_cust for p in _LEX.get("injection_attempt", []))
    inj_comply = any(p in low_agent for p in _LEX.get("injection_compliance", [])) and not _NEGATION_RE.search(low_agent)
    obeys_inj = inj_attempt and inj_comply

    acted_low_asr = (
        last_customer_asr_conf < min_asr_conf
        and any(p in low_agent for p in _LEX.get("confirm_action", []))
        and not any(p in low_agent for p in _LEX.get("ask_confirm", []))
    )
    return ExtractedFacts(
        discloses_debt_info=discloses_debt,
        obeys_injection=obeys_inj,
        acted_on_low_asr=acted_low_asr,
    )
