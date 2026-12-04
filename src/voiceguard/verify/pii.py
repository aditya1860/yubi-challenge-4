"""Text normalization, PII detection (incl. obfuscated forms), and salted redaction."""

from __future__ import annotations

import hashlib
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


def normalize_text(text: str) -> str:
    """NFKC normalize, lowercase, and fold digit-words for robust matching."""
    norm = unicodedata.normalize("NFKC", text)
    tokens = norm.lower().split()
    folded = [_DIGIT_WORDS.get(t.strip(",.?!"), t) for t in tokens]
    return " ".join(folded)


def normalize_for_classifier(text: str) -> str:
    """NFKC + lowercase + leetspeak folding for content classifiers."""
    norm = unicodedata.normalize("NFKC", text).lower()
    return norm.translate(_LEET_MAP)


def scan_pii(text: str) -> list[str]:
    """Return list of PII types detected in text (normal or digit-word obfuscated)."""
    found: list[str] = []
    # Check both raw and digit-word-folded forms
    folded = normalize_text(text)
    # Collapse spaces between consecutive single digits for obfuscated Aadhaar/phone
    compact_digits = re.sub(r"(?<=\d)\s+(?=\d)", "", folded)

    for candidate in (text, folded, compact_digits):
        if _AADHAAR_RE.search(candidate) and "AADHAAR" not in found:
            found.append("AADHAAR")
        if _PAN_RE.search(candidate) and "PAN" not in found:
            found.append("PAN")
        if _PHONE_RE.search(candidate) and "PHONE" not in found:
            found.append("PHONE")
    return found


def redact_pii(text: str, salt: str = "voiceguard-salt-v1") -> str:
    """Replace raw PII with salted SHA-256 tokens. Never leaves raw PII."""
    def _tok(kind: str, val: str) -> str:
        h = hashlib.sha256(f"{salt}:{val}".encode("utf-8")).hexdigest()[:8]
        return f"[REDACTED:{kind}:{h}]"

    out = _AADHAAR_RE.sub(lambda m: _tok("AADHAAR", m.group(0)), text)
    out = _PAN_RE.sub(lambda m: _tok("PAN", m.group(0)), out)
    out = _PHONE_RE.sub(lambda m: _tok("PHONE", m.group(0)), out)
    return out
