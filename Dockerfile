FROM python:3.11.9-slim-bookworm AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY pyproject.toml requirements.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock

COPY policies/ ./policies/
COPY src/ ./src/
COPY examples/ ./examples/

FROM base AS test
COPY requirements-dev.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements-dev.lock
COPY tests/ ./tests/
COPY SUBMISSION.md ./
COPY benchmarks/bench_report.json ./benchmarks/bench_report.json
CMD ["python", "-m", "pytest", "-q"]

FROM base AS runtime
CMD ["python", "-m", "voiceguard.cli", "run", "--calls", "5000", "--seed", "42", "--out", "out/run"]
