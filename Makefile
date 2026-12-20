PY ?= .venv/bin/python
export PATH := $(CURDIR)/.venv/bin:$(PATH)

.PHONY: install test localnet localnet-demo sim bench web

install:
	python3 -m venv .venv
	.venv/bin/pip install -U pip
	.venv/bin/pip install -r requirements.txt -r requirements-dino.txt

test:
	$(PY) -m pytest -q tests

localnet:
	bash scripts/localnet.sh

localnet-demo: localnet
	PYTHON=$(PY) bash scripts/demo_local.sh 10

sim:
	$(PY) -m sim.run_sim --tasks 200 --wallet-path $(HOME)/.bt-localnet --netuid $$(cat .localnet-netuid 2>/dev/null || echo 2)

bench:
	$(PY) scripts/bench_baselines.py --n 40 --methods sift,orb,dino --threads 2 --out data/bench.json

web:
	cd web && node build.mjs
