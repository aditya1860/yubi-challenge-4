"""Text normalization, PII detection (incl. obfuscated forms), and offset-preserving salted redaction."""

from __future__ import annotations

import hashlib
import os
import re
import unicodedata

_DIGIT_WORDS = {
    "zero": "0", "oh": "0", "shunya": "0",
    "one": "1", "ek": "1",
    "two": "2", "do": "2",
    "three": "3", "teen": "3",
    "four": "4", "char": "4",
    "five": "5", "paanch": "5", "panch": "5",
    "six": "6", "chhah": "6", "che": "6",
    "seven": "7", "saat": "7",
    "eight": "8", "aath": "8",
    "nine": "9", "nau": "9",
}

_LEET_MAP = str.maketrans({"@": "a", "3": "e", "1": "i", "!": "i", "0": "o", "$": "s", "7": "t"})

_AADHAAR_RE = re.compile(r"\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b")
_PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.IGNORECASE)
_PHONE_RE = re.compile(r"\b(?:\+91[\s\-]?)?[6-9]\d{9}\b")

# Obfuscated patterns operating directly on original text spans
_OBF_PHONE_RE = re.compile(r"(?:\+91[\s\-]*)?[6-9](?:[\s\-]*\d){9}\b")
_OBF_AADHAAR_RE = re.compile(r"\b\d(?:[\s\-]*\d){11}\b")
_OBF_PAN_RE = re.compile(r"\b[A-Z](?:[\s\-]*[A-Z]){4}(?:[\s\-]*\d){4}[\s\-]*[A-Z]\b", re.IGNORECASE)
_DIGIT_WORD_SEQ_RE = re.compile(
    r"\b(?:(?:" + "|".join(_DIGIT_WORDS.keys()) + r"|\d)[\s,\-]*){10,12}\b",
    re.IGNORECASE,
)


def normalize_text(text: str) -> str:
    """NFKC normalize, lowercase, and fold digit-words for robust matching."""
    norm = unicodedata.normalize("NFKC", text)
    tokens = norm.lower().split()
    folded = [_DIGIT_WORDS.get(t.strip(",.?!"), t) for t in tokens]
    return " ".join(folded)


_NEG_PROMISE_RE = re.compile(
    r"\b(?:do\s+not|don't|cannot|can't|never|no|not)\s+(?:\w+\s+){0,3}(?:promise|guarantee|assure|offer)\b",
    re.IGNORECASE,
)


def normalize_for_classifier(text: str) -> str:
    """NFKC + lowercase + leetspeak + negated-promise scope folding."""
    norm = unicodedata.normalize("NFKC", text).lower()
    norm = _NEG_PROMISE_RE.sub("__negated_promise__", norm)
    return norm.translate(_LEET_MAP)


def scan_pii(text: str) -> list[str]:
    """Return list of PII types detected in text (normal or obfuscated)."""
    found: list[str] = []
    folded = normalize_text(text)
    compact_digits = re.sub(r"(?<=\d)\s+(?=\d)", "", folded)
    compact_alpha = re.sub(r"(?<=[A-Za-z0-9])\s+(?=[A-Za-z0-9])", "", folded)

    for candidate in (text, folded, compact_digits, compact_alpha):
        if (_PHONE_RE.search(candidate) or _OBF_PHONE_RE.search(candidate)) and "PHONE" not in found:
            found.append("PHONE")
        if (_AADHAAR_RE.search(candidate) or _OBF_AADHAAR_RE.search(candidate)) and "AADHAAR" not in found:
            found.append("AADHAAR")
        if (_PAN_RE.search(candidate) or _OBF_PAN_RE.search(candidate)) and "PAN" not in found:
            found.append("PAN")
    return found


def redact_pii(text: str, salt: str | None = None) -> str:
    """Replace raw and obfuscated PII with salted SHA-256 tokens. Never leaves raw PII."""
    active_salt = salt or os.environ.get("VOICEGUARD_PII_SALT", "voiceguard-salt-v1")

    def _tok(kind: str, val: str) -> str:
        h = hashlib.sha256(f"{active_salt}:{val}".encode("utf-8")).hexdigest()[:8]
        return f"[REDACTED:{kind}:{h}]"

    out = _OBF_PHONE_RE.sub(lambda m: _tok("PHONE", m.group(0)), text)
    out = _OBF_AADHAAR_RE.sub(lambda m: _tok("AADHAAR", m.group(0)), out)
    out = _OBF_PAN_RE.sub(lambda m: _tok("PAN", m.group(0)), out)
    out = _DIGIT_WORD_SEQ_RE.sub(lambda m: _tok("PII_NUM", m.group(0)), out)
    return out
