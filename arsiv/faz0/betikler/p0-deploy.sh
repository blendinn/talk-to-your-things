#!/usr/bin/env bash
# Phase 0, part B: deploy the built custom-nodes JAR into the installed taban platform and verify discovery.
set -euo pipefail
T0=$(date +%s)
step() { echo "### $1   (t+$(( $(date +%s) - T0 ))s)"; }
cd /opt/tbsrc/rule-node-examples
JAR=$(ls target/*-custom-nodes.jar | head -1)

step "before: component_descriptor rows"
BEFORE=$(sudo -u postgres psql -d thingsboard -At -c "select count(*) from component_descriptor")
echo "$BEFORE"

step "deploy $JAR -> /usr/share/thingsboard/extensions/"
cp "$JAR" /usr/share/thingsboard/extensions/
chown thingsboard:thingsboard /usr/share/thingsboard/extensions/*.jar
ls -l /usr/share/thingsboard/extensions/

step "restart thingsboard"
R0=$(date +%s)
systemctl restart thingsboard
for i in $(seq 1 90); do
  code=$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8080/login || true)
  if [ "$code" = "200" ]; then echo "UP after $(( $(date +%s) - R0 ))s"; break; fi
  sleep 5
done
[ "$code" = "200" ] || { echo "!!! not up"; journalctl -u thingsboard --no-pager -n 40; exit 1; }

step "verify 1: custom UI bundle served by the platform"
curl -s -o /tmp/served-cnc.js -w 'HTTP %{http_code}, %{size_download} bytes\n' http://localhost:8080/static/rulenode/custom-nodes-config.js
cmp /tmp/served-cnc.js target/classes/public/static/rulenode/custom-nodes-config.js && echo "served file is identical to the built one"

step "verify 2: component_descriptor rows after restart"
AFTER=$(sudo -u postgres psql -d thingsboard -At -c "select count(*) from component_descriptor")
echo "before=$BEFORE after=$AFTER"
sudo -u postgres psql -d thingsboard -At -F '  |  ' -c "select type, name, clazz from component_descriptor where clazz like 'org.thingsboard.rule.engine.node.%' order by 1,2"

step "verify 3: log lines mentioning the custom nodes"
grep -i -E 'TbKeyFilterNode|TbCalculateSumNode|TbGetSumIntoMetadata|custom-nodes' /var/log/thingsboard/thingsboard.log | head -5 | cut -c1-230 || true
echo "(errors since restart mentioning extensions:)"
grep -i -E 'ERROR.*(extensions|custom)' /var/log/thingsboard/thingsboard.log | tail -3 | cut -c1-230 || true
step "done"
