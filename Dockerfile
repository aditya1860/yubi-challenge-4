FROM python:3.11.9-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY pyproject.toml requirements.lock requirements-dev.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock -r requirements-dev.lock

COPY policies/ ./policies/
COPY src/ ./src/
COPY tests/ ./tests/
COPY examples/ ./examples/
COPY SUBMISSION.md ./
COPY benchmarks/bench_report.json ./benchmarks/bench_report.json

RUN pip install --no-cache-dir --no-deps -e .

CMD ["python", "-m", "voiceguard.cli", "run", "--calls", "5000", "--seed", "42", "--out", "out/run"]
