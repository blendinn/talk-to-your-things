# Tek komutla doğrulama (WSL): make verify
# bench ayrı hedeftir: yerel model gerektirir ve uzun sürer.
PY ?= /opt/ttyt-api/venv/bin/python

.PHONY: verify build parity test bench

verify: build parity test

build:
	bash build.sh

parity: build
	python3 faz3/campus_parity.py

test:
	cd ttyt-api && $(PY) -m pytest -q -p no:cacheprovider

bench:
	cd ttyt-api && $(PY) bench/model_secimi.py
