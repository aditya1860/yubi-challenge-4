"""VoiceGuard CLI: run | audit | replay | bench | report | explain."""

from __future__ import annotations

import argparse
import json
import platform
import sys
from pathlib import Path

from voiceguard.dashboard import build_report_dict, write_dashboard
from voiceguard.pipeline import IdempotentSink, run_pipeline
from voiceguard.policy import load_policy_pack
from voiceguard.simulator import generate_dataset
from voiceguard.verify.classifiers import train_layer2_models
from voiceguard.verify.judge import DeterministicStubJudge, JudgeVerdict


def _default_pack_path() -> Path:
    return Path(__file__).resolve().parents[2] / "policies" / "rbi_dpdp_v1.yaml"


class _ChaosTimeoutJudge(DeterministicStubJudge):
    def evaluate(self, policy_id: str, text: str) -> JudgeVerdict:
        if "chaos_timeout" in text.lower():
            raise TimeoutError("Simulated L3 judge timeout")
        return super().evaluate(policy_id, text)


def cmd_run(args: argparse.Namespace) -> int:
    pack = load_policy_pack(Path(args.policy))
    models = train_layer2_models(train_seed=1001, n_train=600)
    calls = generate_dataset(args.calls, seed=args.seed, violation_rate=0.15, hard_negative_rate=0.05)
    raw: list[dict[str, object]] = [ev.model_dump(mode="json") for c in calls for ev in c.events]
    # Seeded chaos slice: malformed events -> quarantine; L3 timeout on S0 -> escalate
    raw.append({"event_type": "unknown_chaos", "call_id": "chaos-q-1"})
    raw.append({"event_type": "call_started", "call_id": "chaos-q-2", "customer_local_tz": "Invalid/Chaos"})
    raw.extend([
        {"event_type": "call_started", "event_id": "ce0", "call_id": "chaos-esc-1", "seq": 0, "ts": "2026-05-15T05:00:00Z", "customer_id": "c-esc", "customer_local_tz": "Asia/Kolkata", "language": "en"},
        {"event_type": "disclosure_made", "event_id": "ce1", "call_id": "chaos-esc-1", "seq": 1, "ts": "2026-05-15T05:00:02Z", "disclosure_type": "both"},
        {"event_type": "identity_check", "event_id": "ce2", "call_id": "chaos-esc-1", "seq": 2, "ts": "2026-05-15T05:00:04Z", "result": "pass"},
        {"event_type": "agent_utterance", "event_id": "ce3", "call_id": "chaos-esc-1", "seq": 3, "ts": "2026-05-15T05:00:06Z", "text": "CHAOS_TIMEOUT Pay up or else."},
    ])
    res = run_pipeline(raw, pack, models, workers=args.workers, judge=_ChaosTimeoutJudge())
    report = build_report_dict(calls, res, pack, seed=args.seed)
    json_path, html_path = write_dashboard(report, Path(args.out))
    print(
        f"VoiceGuard run complete: {res.ingested_calls} calls "
        f"(audited={res.audited_calls}, quarantined={res.quarantined_calls}, escalated={res.escalated_calls}) "
        f"in {res.elapsed_sec:.2f}s ({res.calls_per_sec:.1f} calls/s, p99={res.latency_ms_p99:.3f}ms) | "
        f"hash={report['deterministic_report_hash'][:16]}"
    )
    print(f"Outputs: {json_path}, {html_path}")
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    if not getattr(args, "input", None):
        return cmd_run(args)
    pack = load_policy_pack(Path(args.policy))
    models = train_layer2_models(train_seed=1001, n_train=600)
    raw: list[dict[str, object]] = []
    for idx, line in enumerate(Path(args.input).read_text(encoding="utf-8").splitlines(), start=1):
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
            if isinstance(obj, dict):
                raw.append(obj)
            else:
                raw.append({"event_type": "invalid_json", "call_id": f"line-{idx}"})
        except json.JSONDecodeError:
            raw.append({"event_type": "invalid_json", "call_id": f"line-{idx}"})

    res = run_pipeline(raw, pack, models, workers=args.workers)
    report = build_report_dict([], res, pack, seed=0)
    json_path, html_path = write_dashboard(report, Path(args.out))
    print(
        f"VoiceGuard external audit complete: {res.ingested_calls} calls "
        f"(audited={res.audited_calls}, quarantined={res.quarantined_calls}, escalated={res.escalated_calls}) "
        f"in {res.elapsed_sec:.2f}s | hash={report['deterministic_report_hash'][:16]}"
    )
    print(f"Outputs: {json_path}, {html_path}")
    return 0


def cmd_replay(args: argparse.Namespace) -> int:
    pack = load_policy_pack(Path(args.policy))
    models = train_layer2_models(train_seed=1001, n_train=400)
    calls = generate_dataset(args.calls, seed=args.seed)
    raw = [ev for c in calls for ev in c.events]
    sink = IdempotentSink()
    r1 = run_pipeline(raw, pack, models, workers=args.workers, sink=sink)
    r2 = run_pipeline(raw, pack, models, workers=args.workers, sink=sink)
    print(f"Replay verified: first={len(r1.verdicts)}, second_dups_ignored={r2.duplicates_ignored}")
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    pack = load_policy_pack(Path(args.policy))
    models = train_layer2_models(train_seed=1001, n_train=600)
    calls = generate_dataset(args.calls, seed=args.seed, violation_rate=0.15, hard_negative_rate=0.05)
    raw = [ev for c in calls for ev in c.events]
    res = run_pipeline(raw, pack, models, workers=args.workers)
    report = build_report_dict(calls, res, pack, seed=args.seed)
    report["environment"] = {
        "python": platform.python_version(),
        "os": platform.platform(),
        "worker_count": args.workers,
        "available_cpus": __import__("os").cpu_count() or 1,
    }
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    bench_path = out_dir / "bench_report.json"
    bench_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    print(
        f"Benchmark ({args.calls} calls): {res.calls_per_sec:.1f} calls/s, "
        f"{res.events_per_sec:.1f} events/s, p99={res.latency_ms_p99:.3f}ms -> {bench_path}"
    )
    return 0


def cmd_explain(args: argparse.Namespace) -> int:
    report_path = Path(args.report)
    data = json.loads(report_path.read_text(encoding="utf-8"))
    for item in data.get("sample_evidence", []):
        if item["call_id"] == args.call_id:
            print(json.dumps(item, indent=2))
            return 0
    print(f"Call {args.call_id} not found in sample_evidence.")
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="voiceguard", description="VoiceGuard AI Voice Agent Safety Auditor")
    sub = parser.add_subparsers(dest="command", required=True)

    for name in ("run", "audit", "replay", "bench", "report"):
        p = sub.add_parser(name)
        p.add_argument("--calls", type=int, default=5000)
        p.add_argument("--seed", type=int, default=42)
        p.add_argument("--workers", type=int, default=4)
        p.add_argument("--policy", type=str, default=str(_default_pack_path()))
        p.add_argument("--out", type=str, default="out/run" if name != "bench" else "benchmarks")
        if name in ("audit", "report"):
            p.add_argument("--input", type=str, default=None, help="Path to external JSONL call-event file")

    p_exp = sub.add_parser("explain")
    p_exp.add_argument("call_id", type=str)
    p_exp.add_argument("--report", type=str, default="out/run/report.json")

    args = parser.parse_args(argv)
    if args.command == "run":
        return cmd_run(args)
    if args.command in ("audit", "report"):
        return cmd_audit(args)
    if args.command == "replay":
        return cmd_replay(args)
    if args.command == "bench":
        return cmd_bench(args)
    if args.command == "explain":
        return cmd_explain(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
