# VoiceGuard Benchmark Analysis

## 1. Demo (`5,003` calls)
- **Workload**: `5,003` calls (`audited=5000, quarantined=2, escalated=1`)
- **Runtime**: `12.87s` (**388.7 calls/s**, **p99 = 5.371 ms**, deterministic report hash `e34d6784067d1320`)

## 2. Benchmark (`benchmarks/bench_report.json`)
- **Environment**: `Linux-6.18.58.1-microsoft-standard-WSL2-x86_64-with-glibc2.36`, `Python 3.11.9`, `worker_count=4`, `available_cpus=16`, `seed=42`
- **Throughput**: **1250.39 calls/s** (**10501.33 events/s**)
- **Per-call Latency**: `p50 = 2.575 ms`, `p95 = 3.348 ms`, `p99 = 4.666 ms`, `p99.9 = 6.419 ms`

## 3. Scaling Analysis (100k -> 1M calls/day)
- **100,000 calls/day** ≈ `1.16 calls/s` avg (`30–50 calls/s` peak): single-node `ProcessPoolExecutor` (`494.81 calls/s`) provides `~10x` peak headroom.
- **1,000,000 calls/day** (`300–500 calls/s` peak): single-node memory and in-memory `IdempotentSink` become bottlenecks; remediate via Kafka partitioned by `crc32(call_id)`, stateless horizontal worker pods, and ClickHouse/Parquet sink.
