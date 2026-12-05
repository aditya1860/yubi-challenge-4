# VoiceGuard Final Verification Evidence

## Verified Demo (`5,003` calls)
- **Workload**: `5,003` calls (`audited=5000, quarantined=2, escalated=1`)
- **Runtime**: `12.87s` (`388.7 calls/s`, `p99 = 5.371 ms`, deterministic report hash `e34d6784067d1320`)

## Benchmark (`benchmarks/bench_report.json`)
- **Environment**: `Linux-6.18.58.1-microsoft-standard-WSL2-x86_64-with-glibc2.36`, `Python 3.11.9`, `worker_count=4`, `available_cpus=16`, `seed=42`
- **Throughput & Latency**: `1250.39 calls/s`, `10501.33 events/s`, `p50 = 2.575 ms`, `p95 = 3.348 ms`, `p99 = 4.666 ms`, `p99.9 = 6.419 ms`

## Known Limitations
- Temporal rule logic is in Python (`verify/temporal.py` & `verify/oracle.py`); lexicons, thresholds, and metadata are YAML (`policies/`).
- Dashboard (`dashboard.html`) is a static offline single-file HTML page.
- `ruff`, `mypy`, and `docker` are not installed on this Windows host; Docker verification was run by the candidate on Docker Desktop (Linux / Python 3.11.9).
