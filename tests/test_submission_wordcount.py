"""Enforce SUBMISSION.md <= 800 words, all 8 sections, benchmark cross-check, and FINAL=1 check."""

import json
import os
from pathlib import Path


def test_submission_wordcount_and_sections():
    text = Path("SUBMISSION.md").read_text(encoding="utf-8")
    words = text.split()
    assert len(words) <= 800, f"SUBMISSION.md has {len(words)} words (limit 800)"
    for sec in (
        "1. Problem Definition",
        "2. Solution Approach with usecase",
        "3. User Interface Design",
        "4. System Architecture & Technical Approach",
        "5. Invariants, Concurrency & Edge Conditions",
        "6. Empirical Benchmarks & Performance Metrics",
        "7. Trade-Off Analysis & Scalability Limits",
        "8. AI Assistance Audit Log",
    ):
        assert sec in text, f"Missing section: {sec}"

    bench = json.loads(Path("benchmarks/bench_report.json").read_text(encoding="utf-8"))
    perf = bench["performance"]
    assert str(perf["calls_per_sec"]) in text, f"calls_per_sec {perf['calls_per_sec']} missing from SUBMISSION.md"
    assert str(perf["latency_ms_p99"]) in text, f"latency_ms_p99 {perf['latency_ms_p99']} missing from SUBMISSION.md"

    if os.environ.get("FINAL") == "1":
        for ph in ("[FULL NAME]", "[COLLEGE | ROLL]", "[URL]", "[PENDING_FINAL_SHA]"):
            assert ph not in text, f"Placeholder {ph} still present with FINAL=1"
