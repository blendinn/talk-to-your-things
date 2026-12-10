#!/usr/bin/env bash
# Phase 0 (offline PoC, no repo.thingsboard.io needed): compile the official example rule nodes against the
# jars bundled inside the installed taban platform fat jar (exactly the runtime versions), package, deploy, verify.
set -euo pipefail
export JAVA_HOME=/usr/lib/jvm/java-25-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
T0=$(date +%s)
step() { echo "### $1   (t+$(( $(date +%s) - T0 ))s)"; }
FAT=/usr/share/thingsboard/bin/thingsboard.jar
LIBS=/opt/tbsrc/tb-libs
SRC=/opt/tbsrc/rule-node-examples
OUT=/opt/tbsrc/poc-build
JARNAME=custom-nodes-poc.jar

step "1/6 extract BOOT-INF/lib from the installed thingsboard.jar (zipfile, path-safe)"
mkdir -p "$LIBS"
if [ ! -d "$LIBS/BOOT-INF/lib" ]; then
python3 -I - "$FAT" "$LIBS" <<'PY'
import sys, zipfile
fat, dest = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(fat) as z:
    names = [n for n in z.namelist() if n.startswith('BOOT-INF/lib/') and n.endswith('.jar')]
    for n in names:
        z.extract(n, dest)
print("extracted jars:", len(names))
PY
fi
echo "jars: $(ls "$LIBS"/BOOT-INF/lib/*.jar | wc -l), size: $(du -sh "$LIBS" | cut -f1)"
LOMBOK=$(ls "$LIBS"/BOOT-INF/lib/lombok-*.jar | head -1)
echo "lombok: $(basename "$LOMBOK")"

step "2/6 compile (javac --release 25, Lombok annotation processor)"
rm -rf "$OUT" && mkdir -p "$OUT/classes"
mapfile -t SOURCES < <(find "$SRC/src/main/java" -name '*.java')
echo "source files: ${#SOURCES[@]}"
javac --release 25 -proc:full -processorpath "$LOMBOK" -cp "$LIBS/BOOT-INF/lib/*" -d "$OUT/classes" "${SOURCES[@]}"
echo "classes:"; (cd "$OUT/classes" && find . -name '*.class' | sort)

step "3/6 package JAR (classes + UI config bundle)"
jar --create --file "$OUT/$JARNAME" -C "$OUT/classes" . -C "$SRC/src/main/resources" .
jar tf "$OUT/$JARNAME" | grep -v '/$'
ls -l "$OUT/$JARNAME"

step "4/6 state before"
BEFORE=$(sudo -u postgres psql -d thingsboard -At -c "select count(*) from component_descriptor")
echo "component_descriptor rows before: $BEFORE"

step "5/6 deploy to /usr/share/thingsboard/extensions and restart"
cp "$OUT/$JARNAME" /usr/share/thingsboard/extensions/
chown thingsboard:thingsboard "/usr/share/thingsboard/extensions/$JARNAME"
ls -l /usr/share/thingsboard/extensions/
R0=$(date +%s)
systemctl restart thingsboard
code=000
for i in $(seq 1 90); do
  code=$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8080/login || true)
  if [ "$code" = "200" ]; then echo "UP after $(( $(date +%s) - R0 ))s"; break; fi
  sleep 5
done
if [ "$code" != "200" ]; then
  echo "!!! taban platform not up after restart"; tail -40 /var/log/thingsboard/thingsboard.log | cut -c1-240; exit 1
fi

step "6/6 verify"
echo "--- UI config bundle served by the platform:"
curl -s -o /tmp/served-cnc.js -w 'HTTP %{http_code}, %{size_download} bytes\n' http://localhost:8080/static/rulenode/custom-nodes-config.js
cmp /tmp/served-cnc.js "$SRC/src/main/resources/public/static/rulenode/custom-nodes-config.js" && echo "served file is identical to the source file"
echo "--- component_descriptor:"
AFTER=$(sudo -u postgres psql -d thingsboard -At -c "select count(*) from component_descriptor")
echo "rows before=$BEFORE after=$AFTER"
sudo -u postgres psql -d thingsboard -At -F '  |  ' -c "select type, name, clazz from component_descriptor where clazz like 'org.thingsboard.rule.engine.node.%' order by 1,2"
echo "--- log lines mentioning the custom nodes / errors about them:"
grep -i -E 'TbKeyFilterNode|TbCalculateSumNode|TbGetSumIntoMetadata|custom-nodes' /var/log/thingsboard/thingsboard.log | head -5 | cut -c1-230 || true
grep -E 'ERROR' /var/log/thingsboard/thingsboard.log | grep -i -E 'custom|extensions|TbKeyFilter|TbCalculateSum|TbGetSum' | tail -3 | cut -c1-230 || true
echo "--- java used by the service now:"; ps -o args= -C java | head -1 | cut -c1-120 || true
echo "--- is repo.thingsboard.io back?"
curl -sS -m 15 -o /dev/null -w 'HTTP %{http_code}\n' https://repo.thingsboard.io/artifactory/libs-release-public/org/thingsboard/thingsboard/4.4.0.2/thingsboard-4.4.0.2.pom 2>&1 | tail -1 || true
step "done"
