#!/usr/bin/env bash
# Faz 4: tüm deneyler sırayla (yaklaşık 1 saat). WSL'de root:  bash run_all.sh
cd "$(dirname "$0")" || exit 1
bash run_e1.sh > results/e1.log 2>&1
bash run_e2.sh > results/e2.log 2>&1
bash run_e3.sh > results/e3.log 2>&1
echo "TUMU BITTI" > results/run_all.done
