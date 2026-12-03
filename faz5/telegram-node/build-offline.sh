#!/usr/bin/env bash
# Çevrimdışı derleme + birim test + paketleme (Faz 2'deki yolun aynısı; Maven ve repo.thingsboard.io gerekmez).
# Kullanım (WSL, root): bash build-offline.sh
set -euo pipefail
export JAVA_HOME="${JAVA_HOME:-/usr/lib/jvm/java-17-openjdk-amd64}"
export PATH=$JAVA_HOME/bin:$PATH

HERE=$(cd "$(dirname "$0")" && pwd)
LIBS=/opt/tbsrc/tb-libs/BOOT-INF/lib      # Faz 0'da thingsboard.jar'dan çıkarıldı
WORK=/opt/tbsrc/telegram-build
DL=/opt/tools-dl
T0=$(date +%s)
step() { echo "### $1   (t+$(( $(date +%s) - T0 ))s)"; }
mkdir -p "$WORK" "$DL"

step "1/4 JUnit konsol başlatıcısı (Faz 2'de indirilen, sha1'i o zaman doğrulanmış kopya yeniden kullanılır)"
JUNIT=$(ls "$DL"/junit-platform-console-standalone-*.jar | sort -V | tail -1)
echo "$JUNIT"

step "2/4 ana kodu derle (javac --release 17, Lombok)"
rm -rf "$WORK/main" "$WORK/test" && mkdir -p "$WORK/main" "$WORK/test"
LOMBOK=$(ls "$LIBS"/lombok-*.jar | head -1)
mapfile -t MAIN_SRC < <(find "$HERE/src/main/java" -name '*.java')
javac --release 17 -Xlint:all,-processing -processorpath "$LOMBOK" -cp "$LIBS/*" -d "$WORK/main" "${MAIN_SRC[@]}" 2>&1 | grep -v -E 'sun.misc.Unsafe|lombok.permit|WARNING: Please consider|screen size is bogus' || true
ls "$WORK/main/org/thingsboard/rule/engine/node/notification/"

step "3/4 testleri derle ve çalıştır (JUnit; sahte Telegram sunucusu süreç içinde)"
JACK=$(ls "$LIBS"/jackson-databind-*.jar "$LIBS"/jackson-core-*.jar "$LIBS"/jackson-annotations-*.jar | tr '\n' ':')
mapfile -t TEST_SRC < <(find "$HERE/src/test/java" -name '*.java')
javac --release 17 -Xlint:all -cp "$WORK/main:$JUNIT:$JACK" -d "$WORK/test" "${TEST_SRC[@]}"
java -jar "$JUNIT" execute -cp "$WORK/main:$WORK/test:$JACK" --scan-class-path "$WORK/test" --disable-banner --disable-ansi-colors --details=tree 2>&1 | tail -45

step "4/4 JAR (yalnızca derlenmiş sınıflar)"
jar --create --file "$WORK/telegram-node.jar" -C "$WORK/main" .
ls -l "$WORK/telegram-node.jar"
jar tf "$WORK/telegram-node.jar" | grep -v '/$'
