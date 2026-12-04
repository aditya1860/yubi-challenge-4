FROM python:3.11.9-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY pyproject.toml requirements.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock || pip install --no-cache-dir -r requirements.lock

COPY policies/ ./policies/
COPY src/ ./src/
COPY tests/ ./tests/

RUN pip install --no-cache-dir --no-deps -e .

CMD ["python", "-m", "voiceguard.cli", "run", "--calls", "5000", "--seed", "42", "--out", "out/run"]
