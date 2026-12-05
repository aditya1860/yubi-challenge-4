"""High-throughput sharded audit pipeline with idempotent sink and latency tracking."""

from __future__ import annotations

import hashlib
import time
import zlib
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from voiceguard.events import CallEvent, QuarantineRecord, parse_event
from voiceguard.policy import PolicyPack
from voiceguard.verify.classifiers import CalibratedContentModel
from voiceguard.verify.fusion import CallVerdict, audit_call_events
from voiceguard.verify.judge import Judge


def _stream_hash(events: list[CallEvent]) -> str:
    ordered = sorted(events, key=lambda e: e.seq)
    h = hashlib.sha256()
    for ev in ordered:
        h.update(ev.canonical_hash().encode("ascii"))
    return h.hexdigest()


@dataclass
class IdempotentSink:
    """Deduplicating sink keyed by (call_id, policy_pack_hash, stream_hash)."""

    verdicts: dict[str, CallVerdict] = field(default_factory=dict)
    _dedupe_ledger: set[tuple[str, str, str]] = field(default_factory=set)
    duplicates_ignored: int = 0

    def write(self, verdict: CallVerdict, stream_hash: str) -> bool:
        key = (verdict.call_id, verdict.policy_pack_hash, stream_hash)
        if key in self._dedupe_ledger:
            self.duplicates_ignored += 1
            return False
        self._dedupe_ledger.add(key)
        self.verdicts[verdict.call_id] = verdict
        return True


@dataclass(frozen=True)
class PipelineResult:
    ingested_calls: int
    audited_calls: int
    quarantined_calls: int
    escalated_calls: int
    duplicates_ignored: int
    elapsed_sec: float
    calls_per_sec: float
    events_per_sec: float
    latency_ms_p50: float
    latency_ms_p95: float
    latency_ms_p99: float
    latency_ms_p999: float
    verdicts: dict[str, CallVerdict]
    quarantine: list[QuarantineRecord]


_WORKER_PACK: PolicyPack | None = None
_WORKER_MODELS: dict[str, CalibratedContentModel] | None = None
_WORKER_JUDGE: Judge | None = None


def _init_worker(pack: PolicyPack, models: dict[str, CalibratedContentModel], judge: Judge | None) -> None:
    global _WORKER_PACK, _WORKER_MODELS, _WORKER_JUDGE
    _WORKER_PACK = pack
    _WORKER_MODELS = models
    _WORKER_JUDGE = judge


def _process_shard_mp(shard: list[tuple[str, list[CallEvent]]]) -> list[tuple[CallVerdict, str, float]]:
    assert _WORKER_PACK is not None and _WORKER_MODELS is not None
    out: list[tuple[CallVerdict, str, float]] = []
    for cid, evs in shard:
        c0 = time.perf_counter()
        v = audit_call_events(cid, evs, _WORKER_PACK, _WORKER_MODELS, judge=_WORKER_JUDGE)
        dt_ms = (time.perf_counter() - c0) * 1000.0
        out.append((v, _stream_hash(evs), dt_ms))
    return out


def run_pipeline(
    raw_events: list[dict[str, Any]] | list[CallEvent],
    pack: PolicyPack,
    models: dict[str, CalibratedContentModel],
    *,
    workers: int = 1,
    judge: Judge | None = None,
    sink: IdempotentSink | None = None,
) -> PipelineResult:
    """Ingest, validate, shard by call_id, audit in parallel, and write to idempotent sink."""
    t0 = time.perf_counter()
    active_sink = sink if sink is not None else IdempotentSink()

    # 1. Ingest & validate
    by_call: dict[str, list[CallEvent]] = defaultdict(list)
    quarantine: list[QuarantineRecord] = []
    quarantined_call_ids: set[str] = set()
    total_events = len(raw_events)

    for item in raw_events:
        if isinstance(item, dict):
            ev, q = parse_event(item)
            if q is not None:
                quarantine.append(q)
                quarantined_call_ids.add(q.call_id)
                continue
            assert ev is not None
            by_call[ev.call_id].append(ev)
        else:
            by_call[item.call_id].append(item)

    # Remove calls that had quarantined events from normal audit
    for qcid in quarantined_call_ids:
        by_call.pop(qcid, None)

    ingested_calls = len(by_call) + len(quarantined_call_ids)

    # 2. Deterministic shard by crc32(call_id)
    shards: list[list[tuple[str, list[CallEvent]]]] = [[] for _ in range(max(1, workers))]
    for cid in sorted(by_call.keys()):
        shard_idx = zlib.crc32(cid.encode("utf-8")) % max(1, workers)
        shards[shard_idx].append((cid, by_call[cid]))

    def _process_shard(shard: list[tuple[str, list[CallEvent]]]) -> list[tuple[CallVerdict, str, float]]:
        out: list[tuple[CallVerdict, str, float]] = []
        for cid, evs in shard:
            c0 = time.perf_counter()
            v = audit_call_events(cid, evs, pack, models, judge=judge)
            dt_ms = (time.perf_counter() - c0) * 1000.0
            out.append((v, _stream_hash(evs), dt_ms))
        return out

    latencies_ms: list[float] = []
    batch_verdicts: dict[str, CallVerdict] = {}
    dups_before = active_sink.duplicates_ignored

    if workers <= 1:
        for v, sh, dt_ms in _process_shard(shards[0]):
            active_sink.write(v, sh)
            batch_verdicts[v.call_id] = v
            latencies_ms.append(dt_ms)
    else:
        with ProcessPoolExecutor(
            max_workers=workers,
            initializer=_init_worker,
            initargs=(pack, models, judge),
        ) as pool:
            for shard_res in pool.map(_process_shard_mp, shards):
                for v, sh, dt_ms in shard_res:
                    active_sink.write(v, sh)
                    batch_verdicts[v.call_id] = v
                    latencies_ms.append(dt_ms)

    elapsed = max(time.perf_counter() - t0, 1e-9)
    lat_arr = np.array(latencies_ms, dtype=np.float64) if latencies_ms else np.array([0.0])

    escalated = sum(1 for v in batch_verdicts.values() if v.status == "escalate")
    audited = len(batch_verdicts) - escalated

    return PipelineResult(
        ingested_calls=ingested_calls,
        audited_calls=audited,
        quarantined_calls=len(quarantined_call_ids),
        escalated_calls=escalated,
        duplicates_ignored=active_sink.duplicates_ignored - dups_before,
        elapsed_sec=elapsed,
        calls_per_sec=ingested_calls / elapsed,
        events_per_sec=total_events / elapsed,
        latency_ms_p50=float(np.percentile(lat_arr, 50)),
        latency_ms_p95=float(np.percentile(lat_arr, 95)),
        latency_ms_p99=float(np.percentile(lat_arr, 99)),
        latency_ms_p999=float(np.percentile(lat_arr, 99.9)),
        verdicts=active_sink.verdicts,
        quarantine=quarantine,
    )
