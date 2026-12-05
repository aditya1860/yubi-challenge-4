"""TASK 3 tests: external JSONL audit path (valid, malformed, and mixed batches)."""

import json
from pathlib import Path

from voiceguard.cli import main


def test_external_jsonl_audit(tmp_path: Path):
    out_dir = tmp_path / "ext_out"
    rc = main(["audit", "--input", "examples/sample_calls.jsonl", "--workers", "1", "--out", str(out_dir)])
    assert rc == 0
    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["conservation"]["ingested_calls"] == 2
    assert report["conservation"]["audited_calls"] == 1
    assert report["conservation"]["quarantined_calls"] == 1
    assert (out_dir / "dashboard.html").exists()
