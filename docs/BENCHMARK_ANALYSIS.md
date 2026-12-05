# VoiceGuard Benchmark Analysis

## 1. Docker Desktop (Linux / Python 3.11.9) Demo
- **Cold build**: `228.5s` | **Cached build**: `14.1s`
- **Workload**: `5,003` calls (`audited=5000, quarantined=2, escalated=1`)
- **Runtime**: `5.20s` (**963.0 calls/s**, **p99 = 6.106 ms**, deterministic report hash `61515a80b539f16b`)
- **Automated Tests**: `39 passed in 117.55s`

## 2. 100,000-Call Benchmark (`benchmarks/bench_report.json`)
- **Environment**: `Linux-6.18.58.1-microsoft-standard-WSL2-x86_64-with-glibc2.36`, `Python 3.11.9`, `4` worker processes (`ProcessPoolExecutor`), `seed=42`
- **Throughput**: **494.81 calls/s** (**4155.66 events/s**)
- **Per-call Latency**: `p50 = 7.099 ms`, `p95 = 9.346 ms`, `p99 = 13.032 ms`, `p99.9 = 18.994 ms`

## 3. Scaling Analysis (100k -> 1M calls/day)
- **100,000 calls/day** ≈ `1.16 calls/s` avg (`30–50 calls/s` peak): single-node `ProcessPoolExecutor` (`494.81 calls/s`) provides `~10x` peak headroom.
- **1,000,000 calls/day** (`300–500 calls/s` peak): single-node memory and in-memory `IdempotentSink` become bottlenecks; remediate via Kafka partitioned by `crc32(call_id)`, stateless horizontal worker pods, and ClickHouse/Parquet sink.
