.PHONY: run test bench clean

PYTHON ?= python3

run:
	$(PYTHON) -m voiceguard.cli run --calls 5000 --seed 42 --out out/run

test:
	$(PYTHON) -m pytest -q

bench:
	$(PYTHON) -m voiceguard.cli bench --calls 100000 --seed 42 --out benchmarks

clean:
	rm -rf out/ benchmarks/*.json benchmarks/*.html .pytest_cache
