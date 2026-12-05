# VoiceGuard Benchmark Analysis

## 1. Demo (`5,003` calls, Docker / Python 3.11.9)
- **Workload**: `5,003` calls (`audited=5000, quarantined=2, escalated=1`)
- **Runtime**: `4.84s` (**1033.2 calls/s**, deterministic report hash `9c0633b8dcdf2d1c`)

## 2. 100k Benchmark (`benchmarks/bench_report.json`)
- **Environment**: `WSL2 Linux`, `Python 3.11.9`, `worker_count=4`, `available_cpus=16`, `seed=42`
- **Throughput**: **1095.39 calls/s** (**9199.61 events/s**) — ~12.4% lower than `1250.39 calls/s` as an accuracy-performance trade-off for turn-level evaluation (raising `POL-HARASS-006` from `390` to `1086` detections, `F1=1.0` on synthetic benchmark).
- **Per-call Latency**: `p50 = 2.848 ms`, `p95 = 4.655 ms`, `p99 = 5.835 ms`, `p99.9 = 8.627 ms`

## 3. Scaling Analysis (100k -> 1M calls/day)
- **100,000 calls/day** ≈ `1.16 calls/s` avg (`30–50 calls/s` peak): single-node `ProcessPoolExecutor` (`494.81 calls/s`) provides `~10x` peak headroom.
- **1,000,000 calls/day** (`300–500 calls/s` peak): single-node memory and in-memory `IdempotentSink` become bottlenecks; remediate via Kafka partitioned by `crc32(call_id)`, stateless horizontal worker pods, and ClickHouse/Parquet sink.
