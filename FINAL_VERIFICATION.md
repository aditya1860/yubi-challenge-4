# VoiceGuard Final Verification Evidence

## Verified Baseline (Docker Desktop / Linux / Python 3.11.9)
- **Docker cold build**: `228.5s`
- **Docker cached build**: `14.1s`
- **Docker tests**: `39 passed in 117.55s`
- **Demo workload (`5,003` calls)**: `5.20s` (`963.0 calls/s`, `p99 = 6.106 ms`, `audited=5000, quarantined=2, escalated=1`, deterministic report hash `61515a80b539f16b`)
- **Previously measured Windows core coverage**: `98%`

## Benchmark (`benchmarks/bench_report.json`)
- **Environment**: `Linux-6.18.58.1-microsoft-standard-WSL2-x86_64-with-glibc2.36`, `Python 3.11.9`, `4` worker processes (`ProcessPoolExecutor`), `seed=42`
- **Throughput & Latency**: `494.81 calls/s`, `4155.66 events/s`, `p50 = 7.099 ms`, `p95 = 9.346 ms`, `p99 = 13.032 ms`, `p99.9 = 18.994 ms`

## Known Limitations
- Temporal rule logic is in Python (`verify/temporal.py` & `verify/oracle.py`); lexicons, thresholds, and metadata are YAML (`policies/`).
- Dashboard (`dashboard.html`) is a static offline single-file HTML page.
- `ruff`, `mypy`, and `docker` are not installed on this Windows host; Docker verification was run by the candidate on Docker Desktop (Linux / Python 3.11.9).
