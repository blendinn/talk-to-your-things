#!/usr/bin/env bash
# Kullanım (WSL içinde): bash wsl-run.sh <python-betiği> [argümanlar...]
# ThingsBoard açılana kadar bekler (en fazla 5 dk), sonra Python betiğini çalıştırır.
code=000
for i in $(seq 1 60); do
  code=$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8080/login || true)
  if [ "$code" = "200" ]; then break; fi
  sleep 5
done
echo "ThingsBoard login sayfası: HTTP $code"
[ "$code" = "200" ] || { echo "ThingsBoard açılmadı"; exit 1; }
exec python3 -I "$@"
