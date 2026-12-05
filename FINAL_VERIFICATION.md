# VoiceGuard Final Verification Evidence

## Verified Demo (`5,003` calls, Docker / Python 3.11.9)
- **Workload**: `5,003` calls (`audited=5000, quarantined=2, escalated=1`)
- **Runtime**: `4.84s` (`1033.2 calls/s`, deterministic report hash `9c0633b8dcdf2d1c`, uncached runtime build `50.1s` with base image available)
- **Tests & Lint**: `62` automated tests passed in `169.20s`, Ruff clean, strict Mypy clean (22 source files), `pip check` clean, offline execution verified.

## 100k Benchmark (`benchmarks/bench_report.json`)
- **Environment**: `WSL2 Linux`, `Python 3.11.9`, `worker_count=4`, `available_cpus=16`, `seed=42`
- **Throughput & Latency**: `1095.39 calls/s`, `9199.61 events/s`, `p50 = 2.848 ms`, `p95 = 4.655 ms`, `p99 = 5.835 ms`, `p99.9 = 8.627 ms`
- **Detection**: All 14 policies `F1=1.0` on synthetic benchmark (`POL-HARASS-006`: `1086` violations vs `390` previously).

## Known Limitations
- Temporal rule logic is in Python (`verify/temporal.py` & `verify/oracle.py`); lexicons, thresholds, and metadata are YAML (`policies/`).
- Dashboard (`dashboard.html`) is a static offline single-file HTML page.
- `ruff`, `mypy`, and `docker` are not installed on this Windows host; Docker verification was run by the candidate on Docker Desktop (Linux / Python 3.11.9).
