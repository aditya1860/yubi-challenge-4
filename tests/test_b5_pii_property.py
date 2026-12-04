"""P5 property tests: B5 obfuscated PII redaction leaves zero recoverable PII."""

from hypothesis import given, settings
from hypothesis import strategies as st

from voiceguard.verify.pii import normalize_text, redact_pii, scan_pii

_OBFUSCATED_SAMPLES = [
    "9 8 7 6 5 4 3 2 1 0",
    "+91 98765 43210",
    "98765-43210",
    "4123 4567 8901",
    "4 1 2 3 4 5 6 7 8 9 0 1",
    "four one two three 4567 8901",
    "ABCDE1234F",
    "A B C D E 1 2 3 4 F",
]


@settings(max_examples=100, deadline=None)
@given(
    prefix=st.text(alphabet=st.characters(whitelist_categories=("Ll", "Zs")), min_size=0, max_size=20),
    suffix=st.text(alphabet=st.characters(whitelist_categories=("Ll", "Zs")), min_size=0, max_size=20),
    idx=st.integers(min_value=0, max_value=len(_OBFUSCATED_SAMPLES) - 1),
)
def test_obfuscated_pii_redaction_property(prefix: str, suffix: str, idx: int):
    raw = f"{prefix} {_OBFUSCATED_SAMPLES[idx]} {suffix}"
    redacted = redact_pii(raw)
    assert scan_pii(redacted) == []
    assert scan_pii(normalize_text(redacted)) == []
