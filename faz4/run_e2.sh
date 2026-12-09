#!/usr/bin/env bash
# Faz 4 / Deney 2: cihaz sayısı etkisi. Aynı toplam hız, farklı cihaz sayısı (5 ve 50; 20 cihaz Deney 1'de var).
# Soru: sınır toplam hıza mı yoksa cihaz başına hıza mı bağlı? (Aynı cihazın iletileri sıralı işlenir.)
#   bash run_e2.sh > results/e2.log 2>&1
cd "$(dirname "$0")" || exit 1
for dev in 5 50; do
  bash ../faz1/wsl-run.sh loadtest.py --paths min,k1,cf --rates 100,400 --devices "$dev" --duration 30 --warmup 5 \
       --label olcek --out results/runs.jsonl --skip-existing
done
echo "E2 bitti"
