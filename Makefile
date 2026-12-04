.PHONY: run test bench lint cov clean

PYTHON ?= python3

run:
	PYTHONPATH=src $(PYTHON) -m voiceguard.cli run --calls 5000 --seed 42 --out out/run

test:
	PYTHONPATH=src $(PYTHON) -m pytest -q

bench:
	PYTHONPATH=src $(PYTHON) -m voiceguard.cli bench --calls 100000 --seed 42 --out benchmarks

lint:
	PYTHONPATH=src $(PYTHON) -m ruff check src tests
	PYTHONPATH=src $(PYTHON) -m mypy --strict src

cov:
	PYTHONPATH=src $(PYTHON) -m pytest --cov=voiceguard.verify --cov=voiceguard.pipeline --cov=voiceguard.policy --cov-report=term-missing -q

clean:
	rm -rf out/ .pytest_cache .hypothesis .coverage
