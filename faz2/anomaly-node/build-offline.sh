#!/usr/bin/env bash
# Çevrimdışı derleme + birim test + Java↔Python parite testi + paketleme.
# Maven ve repo.thingsboard.io gerektirmez: kurulu ThingsBoard'un jar'ları (çalışma zamanıyla aynı sürümler) kullanılır.
# Kullanım (WSL, root): bash build-offline.sh
set -euo pipefail
export JAVA_HOME="${JAVA_HOME:-/usr/lib/jvm/java-17-openjdk-amd64}"
export PATH=$JAVA_HOME/bin:$PATH

HERE=$(cd "$(dirname "$0")" && pwd)
FAZ2=$(dirname "$HERE")
FAZ1=$(dirname "$FAZ2")/faz1
LIBS=/opt/tbsrc/tb-libs/BOOT-INF/lib      # Faz 0'da thingsboard.jar'dan çıkarıldı
WORK=/opt/tbsrc/k1-build
DL=/opt/tools-dl
T0=$(date +%s)
step() { echo "### $1   (t+$(( $(date +%s) - T0 ))s)"; }
mkdir -p "$WORK" "$DL"

step "1/6 JUnit konsol başlatıcısı (yerel kopya varsa doğrudan kullanılır)"
if compgen -G "$DL/junit-platform-console-standalone-*.jar" >/dev/null; then
  JUNIT=$(ls "$DL"/junit-platform-console-standalone-*.jar | sort -V | tail -1)
  echo "yerel junit kullanılıyor: $JUNIT ($(sha1sum "$JUNIT" | cut -d' ' -f1))"
else
  BASE=https://repo1.maven.org/maven2/org/junit/platform/junit-platform-console-standalone
  VER=$(curl -fsS "$BASE/maven-metadata.xml" | python3 -I -c "
import re, sys
v = re.findall(r'<version>([^<]+)</version>', sys.stdin.read())
s = sorted((x for x in v if re.fullmatch(r'\d+\.\d+\.\d+', x)), key=lambda x: tuple(map(int, x.split('.'))))
print(s[-1])")
  JUNIT=$DL/junit-platform-console-standalone-$VER.jar
  curl -fsSL -o "$JUNIT" "$BASE/$VER/junit-platform-console-standalone-$VER.jar"
  want=$(curl -fsS "$BASE/$VER/junit-platform-console-standalone-$VER.jar.sha1" | tr -d '[:space:]')
  got=$(sha1sum "$JUNIT" | cut -d' ' -f1)
  echo "junit $VER  sha1 beklenen=$want  gerçek=$got"
  [ "$want" = "$got" ] || { echo "!!! SHA-1 uyuşmuyor"; exit 1; }
fi

step "2/6 ana kodu derle (javac --release 17, Lombok)"
rm -rf "$WORK/main" "$WORK/test" && mkdir -p "$WORK/main" "$WORK/test"
LOMBOK=$(ls "$LIBS"/lombok-*.jar | head -1)
mapfile -t MAIN_SRC < <(find "$HERE/src/main/java" -name '*.java')
javac --release 17 -Xlint:all,-processing -processorpath "$LOMBOK" -cp "$LIBS/*" -d "$WORK/main" "${MAIN_SRC[@]}" 2>&1 | grep -v -E 'sun.misc.Unsafe|lombok.permit|WARNING: Please consider|screen size is bogus' || true
ls "$WORK/main/org/thingsboard/rule/engine/node/analytics/"

step "3/6 testleri derle ve çalıştır (JUnit)"
mapfile -t TEST_SRC < <(find "$HERE/src/test/java" -name '*.java')
javac --release 17 -Xlint:all -cp "$WORK/main:$JUNIT" -d "$WORK/test" "${TEST_SRC[@]}"
java -jar "$JUNIT" execute -cp "$WORK/main:$WORK/test" --scan-class-path "$WORK/test" --disable-banner --disable-ansi-colors --details=tree 2>&1 | tail -40

step "4/6 parite testi: Java dedektörü ↔ Python referansı"
PCP="$WORK/main:$WORK/test"
for spec in "A:data:1" "B:data_b:1" "C1:data_c:1" "C2:data_c:2"; do
  IFS=: read -r name dir h <<< "$spec"
  java -cp "$PCP" org.thingsboard.rule.engine.node.analytics.ParityRunner "$FAZ1/$dir/dataset.csv" "$WORK/java_$name.csv" "$h"
  echo -n "$name (harmonics=$h): "
  python3 -I "$FAZ2/parity_check.py" "$FAZ1/$dir" "$WORK/java_$name.csv" --harmonics "$h"
done

step "5/6 JAR (yalnızca derlenmiş sınıflar; yapılandırma formu yok, düğüm JSON editörüyle ayarlanır)"
jar --create --file "$WORK/anomaly-node.jar" -C "$WORK/main" .
ls -l "$WORK/anomaly-node.jar"
jar tf "$WORK/anomaly-node.jar" | grep -v '/$'

step "6/6 bitti"
