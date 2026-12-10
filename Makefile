# Tek komutla doğrulama (WSL): make verify
# bench ayrı hedeftir: yerel model gerektirir ve uzun sürer.
PY ?= /opt/ttyt-api/venv/bin/python

.PHONY: verify build test bench

verify: build test

build:
	bash build.sh

test:
	cd ttyt-api && $(PY) -m pytest -q -p no:cacheprovider

bench:
	cd ttyt-api && $(PY) ../arsiv/bench/model_secimi.py
