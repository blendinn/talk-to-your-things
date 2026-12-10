#!/usr/bin/env bash
# Faz 4 / Deney 3: calculated field ayarı. TB_QUEUE_CF_POLL_INTERVAL_MS 1000 (varsayılan) -> 100.
# Gözlemlenebilirlik -> ayar döngüsü: Deney 1'de CF yolunun ~0,6-1,1 sn ek gecikmesi görüldü; yml'de CF kuyruğunun yoklama aralığı 1000 ms.
# WSL'de root olarak çalıştırın:  bash run_e3.sh > results/e3.log 2>&1
# Betik sonunda ayarı geri alır ve servisi yeniden başlatır (platform varsayılana döner).
cd "$(dirname "$0")" || exit 1
CONF=/etc/thingsboard/conf/thingsboard.conf
wait_tb() { for i in $(seq 1 80); do [ "$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8080/login)" = "200" ] && return 0; sleep 3; done; return 1; }

grep -q 'TB_QUEUE_CF_POLL_INTERVAL_MS' "$CONF" || echo 'export TB_QUEUE_CF_POLL_INTERVAL_MS=100   # capstone Faz 4 / E3 (geçici)' >> "$CONF"
systemctl restart thingsboard
wait_tb || { echo "TB açılmadı"; exit 1; }
sleep 20
bash ../faz1/wsl-run.sh loadtest.py --paths cf --rates 100 --devices 20 --duration 15 --warmup 5 --label isinma3 --out results/isinma.jsonl
bash ../faz1/wsl-run.sh loadtest.py --paths cf --rates 50,100,200,400,800 --devices 20 --duration 30 --warmup 5 \
     --label cf-poll100 --out results/runs.jsonl --skip-existing

sed -i '/TB_QUEUE_CF_POLL_INTERVAL_MS/d' "$CONF"
systemctl restart thingsboard
wait_tb && echo "ayar geri alındı, TB yeniden başladı"
echo "E3 bitti"
