#!/usr/bin/env bash
# Talk to Your Things — Tekil çevrimdışı derleme ve birim test betiği (Java 17, paket öneki: com.ttyt).
#
# Neden mevcut build-offline.sh betikleri doğrudan alt-süreç olarak çağrılmadı?
# 1) Her iki build-offline.sh betiği LIBS=/opt/tbsrc/tb-libs/BOOT-INF/lib yolunu sabit kodlar;
#    kurulu thingsboard.jar'dan geçici klasöre çıkarılan bağımlılıkları kullanamaz.
# 2) faz2/anomaly-node/build-offline.sh her çalışmada repo1.maven.org'a curl isteği atar
#    (çevrimdışı çalışma ve internetten JUnit indirmeme kuralıyla çelişir).
# 3) Mevcut betikler değiştirilmemesi gerektiği için aynı javac + Lombok + JUnit konsol
#    başlatıcısı adımları burada geçici bağımlılık klasörü ve deterministik sınıf yoluyla koşulur.
#
# Bu betik yalnızca düğümlerin kendi target/ çıktı klasörlerine JAR üretir; DEPLOY ETMEZ.

set -euo pipefail
export LC_ALL=C.UTF-8

ROOT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
export JAVA_HOME="${JAVA_HOME:-/usr/lib/jvm/java-17-openjdk-amd64}"
export PATH="$JAVA_HOME/bin:$PATH"

TB_FAT_JAR="${TB_FAT_JAR:-/usr/share/thingsboard/bin/thingsboard.jar}"
T0=$(date +%s)

log_step() {
  echo "=== $1 (t+$(( $(date +%s) - T0 ))s) ==="
}

# 1. Önkoşul ve araç denetimi
for cmd in javac java jar python3; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "HATA: Gerekli araç bulunamadı: $cmd (JAVA_HOME=$JAVA_HOME)" >&2
    exit 1
  fi
done

if [ ! -r "$TB_FAT_JAR" ]; then
  echo "HATA: Kurulu ThingsBoard arşivine erişilemiyor: $TB_FAT_JAR" >&2
  exit 1
fi

# 2. Yerel JUnit konsol başlatıcısını bul (internetten indirme YOK)
find_junit_jar() {
  if [ -n "${JUNIT_JAR:-}" ]; then
    if [ -s "${JUNIT_JAR}" ]; then
      printf '%s\n' "$JUNIT_JAR"
      return 0
    fi
    return 1
  fi
  local candidate=""
  if compgen -G "/opt/tools-dl/junit-platform-console-standalone-*.jar" >/dev/null; then
    candidate=$(compgen -G "/opt/tools-dl/junit-platform-console-standalone-*.jar" | LC_ALL=C sort -V | tail -n 1)
  elif [ -d "/root/.m2" ]; then
    candidate=$(find /root/.m2 -type f -name 'junit-platform-console-standalone-*.jar' 2>/dev/null | LC_ALL=C sort -V | tail -n 1 || true)
  fi
  if [ -n "$candidate" ] && [ -s "$candidate" ]; then
    printf '%s\n' "$candidate"
    return 0
  fi
  return 1
}

if ! JUNIT_JAR=$(find_junit_jar); then
  echo "HATA: Projede/ortamda önceden indirilmiş JUnit konsol başlatıcısı (junit-platform-console-standalone-*.jar) bulunamadı." >&2
  echo "Kural gereği internetten indirme yapılmadı; lütfen jar dosyasını /opt/tools-dl/ altına ekleyin veya JUNIT_JAR değişkenini tanımlayın." >&2
  exit 1
fi

# 3. Geçici çalışma klasörü oluştur ve çıkışta temizle
TMP_DIR=$(mktemp -d -t ttyt-build.XXXXXX)
trap 'rm -rf "$TMP_DIR"' EXIT

DEPS_DIR="$TMP_DIR/deps"
mkdir -p "$DEPS_DIR"

log_step "1/4 Bağımlılık jar'ları deterministik olarak çıkarılıyor: $TB_FAT_JAR"
EXTRACTED_COUNT=$(python3 -I - "$TB_FAT_JAR" "$DEPS_DIR" <<'PY'
import os
import sys
import zipfile

fat_jar, dest_root = sys.argv[1], sys.argv[2]
prefix = "BOOT-INF/lib/"
real_dest = os.path.realpath(dest_root)

with zipfile.ZipFile(fat_jar, "r") as zf:
    entries = sorted(
        name for name in zf.namelist()
        if name.startswith(prefix)
        and name.endswith(".jar")
        and "/" not in name[len(prefix):]
    )
    if not entries:
        raise SystemExit("BOOT-INF/lib altında hiç bağımlılık jar'ı bulunamadı.")
    for name in entries:
        rel_norm = os.path.normpath(name)
        if rel_norm.startswith("..") or os.path.isabs(rel_norm):
            raise SystemExit(f"Güvensiz arşiv yolu reddedildi: {name}")
        target_path = os.path.realpath(os.path.join(real_dest, rel_norm))
        if not target_path.startswith(real_dest + os.sep):
            raise SystemExit(f"Hedef klasör dışına çıkan arşiv yolu reddedildi: {name}")
        os.makedirs(os.path.dirname(target_path), exist_ok=True)
        with zf.open(name, "r") as src, open(target_path, "wb") as dst:
            dst.write(src.read())

print(len(entries))
PY
)

LIBS_DIR="$DEPS_DIR/BOOT-INF/lib"
mapfile -t SORTED_DEP_JARS < <(find "$LIBS_DIR" -maxdepth 1 -type f -name '*.jar' | LC_ALL=C sort)
if [ "${#SORTED_DEP_JARS[@]}" -eq 0 ]; then
  echo "HATA: Çıkarılan bağımlılık jar listesi boş." >&2
  exit 1
fi

DEPS_CP=$(IFS=:; echo "${SORTED_DEP_JARS[*]}")
LOMBOK_JAR=$(printf '%s\n' "${SORTED_DEP_JARS[@]}" | grep -E '/lombok-[^/]+\.jar$' | head -n 1 || true)
if [ -z "$LOMBOK_JAR" ]; then
  echo "HATA: thingsboard.jar içinde lombok-*.jar bulunamadı." >&2
  exit 1
fi

mapfile -t JACKSON_JARS < <(printf '%s\n' "${SORTED_DEP_JARS[@]}" | grep -E '/jackson-(databind|core|annotations)-[^/]+\.jar$' || true)
JACKSON_CP=$(IFS=:; echo "${JACKSON_JARS[*]}")

echo "Çıkarılan bağımlılık jar sayısı: $EXTRACTED_COUNT"
echo "Lombok: $(basename "$LOMBOK_JAR")"
echo "JUnit : $JUNIT_JAR"

pad_row() {
  python3 -I - "$@" <<'PY'
import sys
c1, c2, c3, c4, c5, c6, c7 = sys.argv[1:8]
print(f"{c1:<16} | {c2:>6} | {c3:>6} | {c4:>6} | {c5:>7} | {c6:<14} | {c7}")
PY
}
# Özet tabloları için diziler
declare -a SUMMARY_LINES=()
OVERALL_STATUS=0
TOTAL_FOUND=0
TOTAL_PASSED=0
TOTAL_FAILED=0
TOTAL_SKIPPED=0

build_and_test_node() {
  local node_name="$1"
  local node_rel_dir="$2"
  local extra_test_cp="$3"
  local step_label="$4"

  local node_dir="$ROOT_DIR/$node_rel_dir"
  local node_work="$TMP_DIR/work-$node_name"
  local out_dir="$node_dir/target"
  local out_jar="$out_dir/$node_name.jar"

  log_step "$step_label $node_name derleniyor ve birim testleri koşuluyor ($node_rel_dir)"

  mkdir -p "$node_work/classes" "$node_work/test-classes"

  mapfile -t main_srcs < <(find "$node_dir/src/main/java" -type f -name '*.java' | LC_ALL=C sort)
  if [ "${#main_srcs[@]}" -eq 0 ]; then
    echo "HATA: $node_name için ana kaynak dosya bulunamadı." >&2
    SUMMARY_LINES+=("$(pad_row "$node_name" "0" "0" "0" "0" "KAYNAK YOK" "-")")
    OVERALL_STATUS=1
    return 0
  fi

  # Ana kaynakları derle (javac çıkış kodunu maskelemeden yakala)
  local proc_args=()
  local javac_major
  javac_major=$(javac -version 2>&1 | sed -E 's/.* ([0-9]+).*/\1/' | head -n 1)
  if [ "${javac_major:-17}" -ge 21 ] 2>/dev/null; then
    proc_args=(-proc:full)
  fi

  local compile_log="$node_work/compile-main.log"
  set +e
  javac \
    -J-XX:+IgnoreUnrecognizedVMOptions \
    -J--sun-misc-unsafe-memory-access=allow \
    --release 17 \
    -encoding UTF-8 \
    -Xlint:all,-path,-processing \
    "${proc_args[@]}" \
    -processorpath "$LOMBOK_JAR" \
    -cp "$DEPS_CP" \
    -d "$node_work/classes" \
    "${main_srcs[@]}" >"$compile_log" 2>&1
  local main_rc=$?
  set -e

  if [ -s "$compile_log" ]; then
    grep -v -E 'screen size is bogus' "$compile_log" || true
  fi
  if [ "$main_rc" -ne 0 ]; then
    echo "HATA: $node_name ana kod derlemesi başarısız oldu (kod=$main_rc)." >&2
    SUMMARY_LINES+=("$(pad_row "$node_name" "0" "0" "0" "0" "DERLEME HATASI" "-")")
    OVERALL_STATUS=1
    return 0
  fi

  # Test kaynaklarını derle
  mapfile -t test_srcs < <(find "$node_dir/src/test/java" -type f -name '*.java' | LC_ALL=C sort)
  if [ "${#test_srcs[@]}" -eq 0 ]; then
    echo "HATA: $node_name için birim test dosyası bulunamadı." >&2
    SUMMARY_LINES+=("$(pad_row "$node_name" "0" "0" "0" "0" "TEST YOK" "-")")
    OVERALL_STATUS=1
    return 0
  fi

  local test_compile_cp="$node_work/classes:$JUNIT_JAR"
  if [ -n "$extra_test_cp" ]; then
    test_compile_cp="$test_compile_cp:$extra_test_cp"
  fi

  local test_compile_log="$node_work/compile-test.log"
  set +e
  javac \
    --release 17 \
    -encoding UTF-8 \
    -Xlint:all \
    -cp "$test_compile_cp" \
    -d "$node_work/test-classes" \
    "${test_srcs[@]}" >"$test_compile_log" 2>&1
  local test_compile_rc=$?
  set -e

  if [ -s "$test_compile_log" ]; then
    grep -v -E 'screen size is bogus' "$test_compile_log" || true
  fi
  if [ "$test_compile_rc" -ne 0 ]; then
    echo "HATA: $node_name test derlemesi başarısız oldu (kod=$test_compile_rc)." >&2
    SUMMARY_LINES+=("$(pad_row "$node_name" "0" "0" "0" "0" "TEST DERLEME" "-")")
    OVERALL_STATUS=1
    return 0
  fi

  # JUnit konsol başlatıcısı ile birim testlerini koş
  local test_run_cp="$node_work/classes:$node_work/test-classes"
  if [ -n "$extra_test_cp" ]; then
    test_run_cp="$test_run_cp:$extra_test_cp"
  fi

  local junit_log="$node_work/junit.log"
  set +e
  java -jar "$JUNIT_JAR" execute \
    -cp "$test_run_cp" \
    --scan-class-path "$node_work/test-classes" \
    --disable-banner \
    --disable-ansi-colors \
    --details=tree >"$junit_log" 2>&1
  local junit_rc=$?
  set -e

  grep -v -E 'screen size is bogus' "$junit_log" || true

  # JUnit özet sayılarını ayrıştır
  local counts
  counts=$(python3 -I - "$junit_log" <<'PY'
import re
import sys

text = open(sys.argv[1], encoding="utf-8", errors="replace").read()
def pick(label):
    m = re.search(rf"\[\s*(\d+)\s+{re.escape(label)}\s*\]", text)
    return int(m.group(1)) if m else -1

found = pick("tests found")
passed = pick("tests successful")
failed = pick("tests failed")
aborted = pick("tests aborted")
skipped = pick("tests skipped")
print(f"{found} {passed} {failed} {aborted} {skipped}")
PY
)
  local found passed failed aborted skipped
  read -r found passed failed aborted skipped <<<"$counts"

  local effective_failed=0
  if [ "$found" -lt 0 ]; then
    found=0; passed=0; failed=0; aborted=0; skipped=0
    effective_failed=1
  else
    effective_failed=$(( failed + aborted ))
  fi

  TOTAL_FOUND=$(( TOTAL_FOUND + found ))
  TOTAL_PASSED=$(( TOTAL_PASSED + passed ))
  TOTAL_FAILED=$(( TOTAL_FAILED + effective_failed ))
  TOTAL_SKIPPED=$(( TOTAL_SKIPPED + skipped ))

  # Düğümün kendi target/ çıktı klasörüne deterministik JAR üret (DEPLOY ETMEZ)
  rm -rf "$out_dir/classes" "$out_dir/test-classes"
  mkdir -p "$out_dir/classes" "$out_dir/test-classes"
  cp -a "$node_work/classes/." "$out_dir/classes/"
  cp -a "$node_work/test-classes/." "$out_dir/test-classes/"

  if [ -d "$node_dir/src/main/resources" ]; then
    jar --create --date=2026-01-01T00:00:00Z --file "$out_jar" \
      -C "$node_work/classes" . \
      -C "$node_dir/src/main/resources" .
  else
    jar --create --date=2026-01-01T00:00:00Z --file "$out_jar" \
      -C "$node_work/classes" .
  fi

  local rel_jar="$node_rel_dir/target/$node_name.jar"
  local status_text="GEÇTİ"
  if [ "$junit_rc" -ne 0 ] || [ "$found" -le 0 ] || [ "$effective_failed" -ne 0 ]; then
    status_text="KALDI"
    OVERALL_STATUS=1
  fi

  echo "-> $node_name özeti: toplam=$found, geçti=$passed, kaldı=$effective_failed, atlandı=$skipped [$status_text] -> $rel_jar"
  SUMMARY_LINES+=("$(pad_row "$node_name" "$found" "$passed" "$effective_failed" "$skipped" "$status_text" "$rel_jar")")
}

build_and_test_node "anomaly-node"  "faz2/anomaly-node"  ""            "2/4"
build_and_test_node "telegram-node" "faz5/telegram-node" "$JACKSON_CP" "3/4"

log_step "4/4 Genel Derleme ve Birim Test Özeti"
pad_row "Düğüm" "Toplam" "Geçti" "Kaldı" "Atlandı" "Durum" "Üretilen JAR (deploy edilmedi)"
printf '%s\n' "-----------------+--------+--------+--------+---------+----------------+----------------------------------------------"
for line in "${SUMMARY_LINES[@]}"; do
  printf '%s\n' "$line"
done
printf '%s\n' "-----------------+--------+--------+--------+---------+----------------+----------------------------------------------"

FINAL_LABEL="BAŞARILI"
if [ "$OVERALL_STATUS" -ne 0 ]; then
  FINAL_LABEL="BAŞARISIZ"
fi
pad_row "TOPLAM" "$TOTAL_FOUND" "$TOTAL_PASSED" "$TOTAL_FAILED" "$TOTAL_SKIPPED" "$FINAL_LABEL" ""

if [ "$OVERALL_STATUS" -ne 0 ]; then
  echo "SONUÇ: En az bir düğümde derleme veya birim test hatası oluştu." >&2
  exit 1
fi

echo "SONUÇ: Tüm düğümler çevrimdışı derlendi ve tüm birim testleri geçti ($TOTAL_PASSED/$TOTAL_FOUND)."
