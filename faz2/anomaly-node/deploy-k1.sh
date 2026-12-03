#!/usr/bin/env bash
# anomaly-node.jar'ı kurulu ThingsBoard'un extensions klasörüne kopyalar, servisi yeniden başlatır ve düğümün
# component_descriptor tablosuna kaydolduğunu doğrular. (WSL, root)
set -euo pipefail
JAR=/opt/tbsrc/k1-build/anomaly-node.jar
T0=$(date +%s)
step() { echo "### $1   (t+$(( $(date +%s) - T0 ))s)"; }

step "önce: component_descriptor satır sayısı"
BEFORE=$(sudo -u postgres psql -d thingsboard -At -c "select count(*) from component_descriptor")
echo "$BEFORE"

step "kopyala -> /usr/share/thingsboard/extensions/ ve yeniden başlat"
cp "$JAR" /usr/share/thingsboard/extensions/anomaly-node.jar
chown thingsboard:thingsboard /usr/share/thingsboard/extensions/anomaly-node.jar
ls -l /usr/share/thingsboard/extensions/
R0=$(date +%s)
flock /tmp/ttyt-tb.lock systemctl restart thingsboard
code=000
for i in $(seq 1 90); do
  code=$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8080/login || true)
  if [ "$code" = "200" ]; then echo "açıldı: $(( $(date +%s) - R0 )) sn"; break; fi
  sleep 5
done
[ "$code" = "200" ] || { echo "!!! açılmadı"; tail -40 /var/log/thingsboard/thingsboard.log | cut -c1-240; exit 1; }

step "doğrulama: component_descriptor"
AFTER=$(sudo -u postgres psql -d thingsboard -At -c "select count(*) from component_descriptor")
echo "satır sayısı: önce=$BEFORE sonra=$AFTER"
sudo -u postgres psql -d thingsboard -At -F '  |  ' -c "select type, name, clazz from component_descriptor where clazz like '%analytics.AnomalyDetectionNode%'"
step "bitti"
