#!/usr/bin/env bash
# Faz 4 / Deney 1: dört yol x hız merdiveni (20 cihaz). WSL'de root olarak çalıştırın:
#   bash run_e1.sh > results/e1.log 2>&1
# Tekrar çalıştırılabilir: var olan (etiket, yol, hız) koşuları atlanır.
cd "$(dirname "$0")" || exit 1
# ısınma: JIT ve bağlantı havuzları ısınsın (sonuçlara girmez)
bash ../faz1/wsl-run.sh loadtest.py --paths root --rates 200 --devices 20 --duration 15 --warmup 5 \
     --label isinma --out results/isinma.jsonl
bash ../faz1/wsl-run.sh loadtest.py --paths min,root,k1,cf --rates 50,100,200,400,800,1600,3200,6400,12800 \
     --devices 20 --duration 30 --warmup 5 --label ana --out results/runs.jsonl \
     --stop-when-saturated --skip-existing
echo "E1 bitti"
