#!/usr/bin/env bash
# Görev A1: taban platform 4.4 (BUSL 1.1) kurulumunu yedekleyip geri yüklemeyle doğrulayan ve
# Apache 2.0 lisanslı taban platform 4.3.1.9 + OpenJDK 17 tabanına geçiren tekrar çalıştırılabilir betik.
#
# Kullanım (WSL, root):
#   bash ops/migrate-to-43.sh --backup-only   # Yalnızca 4.4 yedeğini alır ve boş DB'de doğrular
#   bash ops/migrate-to-43.sh                 # Yedek doğrulaması + 4.3.1.9 kurulumu + doğrulama
#   bash ops/migrate-to-43.sh --verify-only   # Kurulu 4.3.1.9 durumunu doğrular

set -euo pipefail
export LC_ALL=C.UTF-8
export DEBIAN_FRONTEND=noninteractive

MODE="${1:-full}"
LOCK_FILE="/tmp/ttyt-tb.lock"

TB_VER="4.3.1.9"
TB_TAG="v4.3.1.9"
DEB_URL="https://github.com/thingsboard/thingsboard/releases/download/${TB_TAG}/thingsboard-${TB_VER}.deb"
EXPECTED_DEB_SHA256="24b69455fe3812aa4524f94e229f6ec37225d7e5f79f231066fd301750da7e3d"
DL_DIR="/opt/tbdl"
DEB_PATH="${DL_DIR}/thingsboard-${TB_VER}.deb"
SRC_43="/opt/tbsrc/thingsboard-4.3"

BACKUP_DIR="/opt/ttyt-yedek/4.4"
BACKUP_DB_FILE="${BACKUP_DIR}/thingsboard-4.4.pgdump"
BACKUP_MARKER="${BACKUP_DIR}/.backup_verified"
VERIFY_DB="thingsboard_yedek_dogrulama"

JAVA17_HOME="/usr/lib/jvm/java-17-openjdk-amd64"
TB_CONF="/etc/thingsboard/conf/thingsboard.conf"
FAZ4_PRE_CONF="/opt/tbsrc/thingsboard.conf.faz4-oncesi"

T0=$(date +%s)
log() {
  echo "[migrate-to-43 +$(( $(date +%s) - T0 ))s] $*"
}

die() {
  echo "[migrate-to-43 HATA] $*" >&2
  exit 1
}

if [ "$(id -u)" -ne 0 ]; then
  die "Bu betik WSL içinde root olarak çalıştırılmalıdır."
fi

ensure_downloads_and_prechecks() {
  log "1/6 İndirmeler ve 'Önce Doğrulanacaklar' 1-3 kontrol ediliyor..."
  mkdir -p "$DL_DIR" "/opt/tbsrc"

  if [ ! -f "$DEB_PATH" ]; then
    log "thingsboard-${TB_VER}.deb indiriliyor: ${DEB_URL}"
    curl -fL --retry 3 -o "$DEB_PATH" "$DEB_URL"
  fi

  local actual_sha
  actual_sha=$(sha256sum "$DEB_PATH" | cut -d' ' -f1)
  if [ "$actual_sha" != "$EXPECTED_DEB_SHA256" ]; then
    die "SHA-256 uyuşmuyor: beklenen=${EXPECTED_DEB_SHA256}, gerçek=${actual_sha}"
  fi
  log "Paket doğrulandı: ${DEB_PATH} (SHA-256 OK)"

  if [ ! -d "${SRC_43}/.git" ]; then
    rm -rf "$SRC_43"
    log "${TB_TAG} sığ klonu alınıyor -> ${SRC_43}"
    git clone --branch "$TB_TAG" --depth 1 https://github.com/thingsboard/thingsboard.git "$SRC_43"
  fi

  # Önce Doğrulanacaklar 1: Lisans Apache 2.0 değilse HİÇBİR ŞEY KALDIRMA!
  if [ ! -f "${SRC_43}/LICENSE" ]; then
    die "${SRC_43}/LICENSE bulunamadı! İşlem durduruldu."
  fi
  if ! grep -q "Apache License" "${SRC_43}/LICENSE" || ! grep -q "Version 2.0, January 2004" "${SRC_43}/LICENSE"; then
    die "${SRC_43}/LICENSE Apache 2.0 değil! Hiçbir şey kaldırılmadan durduruldu."
  fi
  if grep -qiE "Business Source License|BUSL" "${SRC_43}/LICENSE"; then
    die "${SRC_43}/LICENSE içinde BUSL ibaresi bulundu! Hiçbir şey kaldırılmadan durduruldu."
  fi
  log "Lisans doğrulandı: ${TB_TAG} LICENSE dosyası Apache License 2.0."

  # Önce Doğrulanacaklar 2: Java 17 hedef doğrulaması
  if ! grep -q "<maven.compiler.target>17</maven.compiler.target>" "${SRC_43}/pom.xml"; then
    die "${SRC_43}/pom.xml içinde Java 17 derleme hedefi doğrulanamadı."
  fi
  local depends_line
  depends_line=$(dpkg-deb -f "$DEB_PATH" Depends || true)
  echo "$depends_line" | grep -q "openjdk-17-jre" || die ".deb Depends alanında openjdk-17-jre bulunamadı: $depends_line"
  log "Çalışma zamanı doğrulandı: Java 17 (.deb Depends + pom.xml target=17)."

  # Önce Doğrulanacaklar 3: AI models, AI request düğümü ve OLLAMA kontrolü
  [ -f "${SRC_43}/application/src/main/java/org/thingsboard/server/controller/AiModelController.java" ] \
    || die "4.3 kaynağında AiModelController bulunamadı."
  [ -f "${SRC_43}/rule-engine/rule-engine-components/src/main/java/org/thingsboard/rule/engine/ai/TbAiNode.java" ] \
    || die "4.3 kaynağında TbAiNode (AI request) bulunamadı."
  grep -q "OLLAMA" "${SRC_43}/common/data/src/main/java/org/thingsboard/server/common/data/ai/provider/AiProvider.java" \
    || die "4.3 kaynağında AiProvider.OLLAMA bulunamadı."
  log "AI yetenekleri doğrulandı: AiModelController, TbAiNode ('AI request') ve OLLAMA sağlayıcısı mevcut."
}

backup_and_verify_44() {
  if [ -f "$BACKUP_MARKER" ] && [ -s "$BACKUP_DB_FILE" ] && [ -f "${BACKUP_DIR}/conf/thingsboard.conf" ]; then
    log "2/6 Doğrulanmış 4.4 yedeği zaten mevcut (${BACKUP_MARKER}), üzerine yazılmadı."
    cat "${BACKUP_DIR}/dogrulama-ozeti.txt" || true
    return 0
  fi

  local installed_ver
  installed_ver=$(dpkg-query -W -f='${Version}' thingsboard 2>/dev/null || echo "none")
  if [[ "$installed_ver" != 4.4.* ]]; then
    die "Doğrulanmış 4.4 yedeği yok ve kurulu taban platform sürümü 4.4.x değil (kurulu: ${installed_ver}). Güvenlik için durduruldu."
  fi

  log "2/6 taban platform ${installed_ver} yedeği alınıyor -> ${BACKUP_DIR}"
  mkdir -p "$BACKUP_DIR"
  chmod 755 "/opt/ttyt-yedek" "$BACKUP_DIR"

  systemctl start postgresql
  log "Tutarlı yedek için thingsboard servisi geçici durduruluyor..."
  systemctl stop thingsboard || true

  rm -rf "${BACKUP_DIR}/conf" "${BACKUP_DIR}/public" "${BACKUP_DIR}/extensions" "${BACKUP_DIR}/logs" "${BACKUP_DIR}/tb-libs"
  # /etc/thingsboard/conf bir sembolik bağ (/usr/share/thingsboard/conf) olduğundan -rL ile gerçek dosyaları kopyala
  cp -rL /etc/thingsboard/conf "${BACKUP_DIR}/conf"
  chmod -R go-rwx "${BACKUP_DIR}/conf"
  if [ -d /usr/share/thingsboard/conf/public ]; then
    cp -a /usr/share/thingsboard/conf/public "${BACKUP_DIR}/public"
  fi
  if [ -d /usr/share/thingsboard/extensions ]; then
    cp -a /usr/share/thingsboard/extensions "${BACKUP_DIR}/extensions"
  fi
  if [ -d /var/log/thingsboard ]; then
    cp -a /var/log/thingsboard "${BACKUP_DIR}/logs"
  fi
  if [ -d /opt/tbsrc/tb-libs ]; then
    cp -a /opt/tbsrc/tb-libs "${BACKUP_DIR}/tb-libs"
  fi

  log "PostgreSQL pg_dump alınıyor (${BACKUP_DB_FILE})..."
  rm -f "$BACKUP_DB_FILE"
  sudo -u postgres pg_dump -Fc -Z 1 -d thingsboard > "$BACKUP_DB_FILE"
  chmod 644 "$BACKUP_DB_FILE"
  ls -lh "$BACKUP_DB_FILE"

  log "Yedek boş veritabanına (${VERIFY_DB}) geri yüklenerek doğrulanıyor..."
  sudo -u postgres dropdb --if-exists "$VERIFY_DB"
  sudo -u postgres createdb "$VERIFY_DB"
  sudo -u postgres pg_restore -j 4 -d "$VERIFY_DB" "$BACKUP_DB_FILE"
  chmod 600 "$BACKUP_DB_FILE"
  chmod 700 "/opt/ttyt-yedek" "$BACKUP_DIR"

  local orig_base rest_base orig_all rest_all orig_dev rest_dev orig_rc rest_rc orig_cf rest_cf
  orig_base=$(sudo -u postgres psql -d thingsboard -At -c "SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE';")
  rest_base=$(sudo -u postgres psql -d "$VERIFY_DB" -At -c "SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE';")
  orig_all=$(sudo -u postgres psql -d thingsboard -At -c "SELECT count(*) FROM pg_tables WHERE schemaname NOT IN ('pg_catalog','information_schema');")
  rest_all=$(sudo -u postgres psql -d "$VERIFY_DB" -At -c "SELECT count(*) FROM pg_tables WHERE schemaname NOT IN ('pg_catalog','information_schema');")
  orig_dev=$(sudo -u postgres psql -d thingsboard -At -c "SELECT count(*) FROM device;")
  rest_dev=$(sudo -u postgres psql -d "$VERIFY_DB" -At -c "SELECT count(*) FROM device;")
  orig_rc=$(sudo -u postgres psql -d thingsboard -At -c "SELECT count(*) FROM rule_chain;")
  rest_rc=$(sudo -u postgres psql -d "$VERIFY_DB" -At -c "SELECT count(*) FROM rule_chain;")
  orig_cf=$(sudo -u postgres psql -d thingsboard -At -c "SELECT count(*) FROM calculated_field;")
  rest_cf=$(sudo -u postgres psql -d "$VERIFY_DB" -At -c "SELECT count(*) FROM calculated_field;")

  cat > "${BACKUP_DIR}/dogrulama-ozeti.txt" <<EOF
Tarih (UTC): $(date -u +%Y-%m-%dT%H:%M:%SZ)
Kaynak paket: thingsboard ${installed_ver}
Yedek dosyası: ${BACKUP_DB_FILE} ($(stat -c%s "$BACKUP_DB_FILE") bayt)
public BASE TABLE sayısı : kaynak=${orig_base} | geri_yüklenen=${rest_base}
toplam kullanıcı tablosu : kaynak=${orig_all}  | geri_yüklenen=${rest_all}
device satır sayısı      : kaynak=${orig_dev}  | geri_yüklenen=${rest_dev}
rule_chain satır sayısı  : kaynak=${orig_rc}   | geri_yüklenen=${rest_rc}
calculated_field sayısı  : kaynak=${orig_cf}   | geri_yüklenen=${rest_cf}
EOF
  cat "${BACKUP_DIR}/dogrulama-ozeti.txt"

  sudo -u postgres dropdb "$VERIFY_DB"

  if [ "$orig_base" -le 0 ] || [ "$orig_base" != "$rest_base" ] || [ "$orig_all" != "$rest_all" ] || [ "$orig_dev" != "$rest_dev" ]; then
    die "Yedek geri yükleme tablo/satır sayıları eşleşmedi! İşlem durduruldu."
  fi

  touch "$BACKUP_MARKER"
  log "4.4 yedeği ve geri yükleme doğrulaması BAŞARILI."
}

install_openjdk17() {
  log "3/6 OpenJDK 17 kuruluyor ve varsayılan Java 17 olarak ayarlanıyor..."
  if ! dpkg -s openjdk-17-jdk-headless >/dev/null 2>&1 || ! dpkg -s openjdk-17-jre-headless >/dev/null 2>&1; then
    apt-get update -qq
    apt-get install -y -qq openjdk-17-jdk-headless openjdk-17-jre-headless
  fi
  [ -x "${JAVA17_HOME}/bin/java" ] || die "${JAVA17_HOME}/bin/java bulunamadı."
  [ -x "${JAVA17_HOME}/bin/javac" ] || die "${JAVA17_HOME}/bin/javac bulunamadı."

  for tool in java javac jar javap; do
    if [ -x "${JAVA17_HOME}/bin/${tool}" ] && update-alternatives --list "$tool" >/dev/null 2>&1; then
      update-alternatives --set "$tool" "${JAVA17_HOME}/bin/${tool}"
    fi
  done
  java -version 2>&1 | head -n 2
  javac -version
}

extract_43_libs() {
  local fat_jar="/usr/share/thingsboard/bin/thingsboard.jar"
  local dest_dir="/opt/tbsrc/tb-libs"
  log "4.3 bağımlılık jar'ları /opt/tbsrc/tb-libs altına çıkarılıyor..."
  rm -rf "$dest_dir"
  mkdir -p "$dest_dir"
  python3 -I - "$fat_jar" "$dest_dir" <<'PY'
import os, sys, zipfile
fat_jar, dest_root = sys.argv[1], sys.argv[2]
prefix = "BOOT-INF/lib/"
with zipfile.ZipFile(fat_jar, "r") as zf:
    entries = sorted(n for n in zf.namelist() if n.startswith(prefix) and n.endswith(".jar") and "/" not in n[len(prefix):])
    for name in entries:
        target = os.path.join(dest_root, name)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with zf.open(name, "r") as src, open(target, "wb") as dst:
            dst.write(src.read())
print(f"Çıkarılan 4.3 jar sayısı: {len(entries)}")
PY
}

configure_thingsboard_conf() {
  log "5/6 ${TB_CONF} yapılandırılıyor (NON_PRODUCTION_USE/TB_LICENSE_SECRET olmadan + Faz 4 Prometheus farkıyla)..."
  [ -f "${BACKUP_DIR}/conf/thingsboard.conf" ] || die "Yedek thingsboard.conf bulunamadı!"

  if [ ! -f "${TB_CONF}.43-varsayilan" ]; then
    cp -a "$TB_CONF" "${TB_CONF}.43-varsayilan"
  fi

  # Parolayı ekrana yazdırmadan Python ile güvenli biçimde birleştir
  python3 -I - "${TB_CONF}.43-varsayilan" "${BACKUP_DIR}/conf/thingsboard.conf" "$FAZ4_PRE_CONF" "$TB_CONF" "$JAVA17_HOME" <<'PY'
import os, re, sys

base_43_path, old_44_path, faz4_pre_path, out_path, java17_home = sys.argv[1:6]

base_text = open(base_43_path, encoding="utf-8").read().rstrip() + "\n"
old_lines = open(old_44_path, encoding="utf-8").read().splitlines()

db_pw = None
for line in old_lines:
    m = re.match(r"^\s*export\s+SPRING_DATASOURCE_PASSWORD=(.*)$", line)
    if m:
        db_pw = m.group(1).strip()
        break

if not db_pw:
    raise SystemExit("Yedek thingsboard.conf içinde SPRING_DATASOURCE_PASSWORD bulunamadı!")

# Faz 4 Prometheus farkını thingsboard.conf.faz4-oncesi ile 4.4 yedeği arasındaki farktan çıkar
prom_lines = []
if os.path.exists(faz4_pre_path):
    pre_set = set(line.strip() for line in open(faz4_pre_path, encoding="utf-8").read().splitlines())
    for line in old_lines:
        s = line.strip()
        if s and s not in pre_set:
            if any(bad in s for bad in ("NON_PRODUCTION_USE", "TB_LICENSE_SECRET")):
                continue
            prom_lines.append(line)
else:
    prom_lines = [
        "# --- capstone Faz 4: gözlemlenebilirlik (Prometheus) ---",
        "export METRICS_ENDPOINTS_EXPOSE=prometheus",
        "export TB_QUEUE_RULE_ENGINE_PROMETHEUS_STATS_ENABLED=true",
    ]

extra_block = [
    "",
    "# --- Talk to Your Things: OpenJDK 17 & PostgreSQL ---",
    f"export JAVA_HOME={java17_home}",
    "export DATABASE_TS_TYPE=sql",
    "export SPRING_DATASOURCE_URL=jdbc:postgresql://localhost:5432/thingsboard",
    "export SPRING_DATASOURCE_USERNAME=postgres",
    f"export SPRING_DATASOURCE_PASSWORD={db_pw}",
    "export SQL_POSTGRES_TS_KV_PARTITIONING=MONTHS",
    'export JAVA_OPTS="$JAVA_OPTS -Xms512M -Xmx1536M"',
    "export TB_ANONYMOUS_USAGE_REPORTING=false",
    "export COMMUNITY_GRANT_ENABLED=false",
    "",
    "# --- Talk to Your Things: kendi kural düğümlerimiz (com.ttyt) eklenti taramasına dahil ---",
    "export PLUGINS_SCAN_PACKAGES=org.thingsboard.server.extensions,org.thingsboard.rule.engine,com.ttyt",
    "",
    "# --- Talk to Your Things (C2): kullanılmayan aktarımlar ve uç (edge) desteği kapalı (analiz/kullanim-envanteri.md) ---",
    "export COAP_ENABLED=false",
    "export COAP_SERVER_ENABLED=false",
    "export DEVICE_CONNECTIVITY_COAP_ENABLED=false",
    "export LWM2M_ENABLED=false",
    "export SNMP_ENABLED=false",
    "export EDGES_ENABLED=false",
    "",
    *prom_lines,
    "",
]

combined = base_text + "\n".join(extra_block)
# Güvenlik ağı: NON_PRODUCTION_USE ve TB_LICENSE_SECRET kesinlikle bulunmamalı
filtered_lines = [
    ln for ln in combined.splitlines()
    if "NON_PRODUCTION_USE" not in ln and "TB_LICENSE_SECRET" not in ln
]
final_text = "\n".join(filtered_lines) + "\n"

with open(out_path, "w", encoding="utf-8") as f:
    f.write(final_text)
PY

  chown thingsboard:thingsboard "$TB_CONF"
  chmod 640 "$TB_CONF"

  if grep -qE "NON_PRODUCTION_USE|TB_LICENSE_SECRET" "$TB_CONF"; then
    die "thingsboard.conf içinde yasaklı lisans satırı kaldı!"
  fi
  grep -q "METRICS_ENDPOINTS_EXPOSE=prometheus" "$TB_CONF" || die "Prometheus ayarı uygulanamadı!"
}

install_43_and_db() {
  [ -f "$BACKUP_MARKER" ] || die "4.4 yedeği doğrulanmadan 4.4 kaldırılamaz!"
  local migrated_marker="${BACKUP_DIR}/.migrated_to_${TB_VER}"

  local installed_ver
  installed_ver=$(dpkg-query -W -f='${Version}' thingsboard 2>/dev/null || echo "none")
  if [ "$installed_ver" = "${TB_VER}-1" ] && [ -f "$migrated_marker" ] && [ "${FORCE_REINSTALL:-0}" != "1" ]; then
    log "4/6 taban platform ${TB_VER}-1 ve veritabanı zaten kurulu; yapılandırma kontrol ediliyor..."
    configure_thingsboard_conf
    if [ ! -f /opt/tbsrc/tb-libs/BOOT-INF/lib/rule-engine-api-${TB_VER}.jar ]; then
      extract_43_libs
    fi
    systemctl daemon-reload
    if ! systemctl is-active --quiet thingsboard; then
      systemctl start thingsboard
    fi
    return 0
  fi

  if [ "$installed_ver" != "${TB_VER}-1" ] || [ "${FORCE_REINSTALL:-0}" = "1" ]; then
    log "4/6 taban platform 4.4 kaldırılıyor ve taban platform ${TB_VER} kuruluyor..."
    systemctl stop thingsboard || true

    if dpkg -s thingsboard >/dev/null 2>&1; then
      apt-get remove --purge -y thingsboard
    fi

    # 4.4'ten kalan arayüz katmanı (chunk-*.js) ve Java 25 eklenti jar'larını temizle (yedekleri /opt/ttyt-yedek/4.4 altında)
    rm -rf /usr/share/thingsboard/conf/public
    rm -f /usr/share/thingsboard/extensions/*.jar
    rm -rf /var/log/thingsboard/*

    dpkg -i "$DEB_PATH"
  fi

  systemctl daemon-reload
  systemctl stop thingsboard || true
  rm -rf /var/log/thingsboard/*

  extract_43_libs
  configure_thingsboard_conf

  log "Sıfır PostgreSQL 'thingsboard' veritabanı oluşturuluyor ve install.sh --loadDemo çalıştırılıyor..."
  systemctl start postgresql
  sudo -u postgres dropdb --if-exists thingsboard
  sudo -u postgres createdb thingsboard

  /usr/share/thingsboard/bin/install/install.sh --loadDemo

  # install.sh sırasındaki günlükleri ayrı sakla, çalışma zamanı günlüğü temiz başlasın
  if [ -f /var/log/thingsboard/thingsboard.log ]; then
    mv /var/log/thingsboard/thingsboard.log /var/log/thingsboard/install-43.log
  fi

  touch "$migrated_marker"
  log "thingsboard servisi başlatılıyor..."
  systemctl start thingsboard
}

verify_43_runtime() {
  log "6/6 taban platform 4.3 çalışma zamanı doğrulanıyor..."
  local code="000"
  for _ in $(seq 1 90); do
    code=$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8080/login || true)
    if [ "$code" = "200" ]; then
      break
    fi
    sleep 2
  done
  echo "HTTP /login durum kodu: ${code}"
  if [ "$code" != "200" ]; then
    tail -n 60 /var/log/thingsboard/thingsboard.log /var/log/thingsboard/thingsboard.out 2>/dev/null || true
    die "http://localhost:8080/login 200 dönmedi (kod=${code})!"
  fi

  local prom_code
  prom_code=$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8080/actuator/prometheus || true)
  echo "HTTP /actuator/prometheus durum kodu: ${prom_code}"
  [ "$prom_code" = "200" ] || die "/actuator/prometheus 200 dönmedi (kod=${prom_code})!"

  local bad_log=""
  bad_log=$(grep -iE "Development mode|NON_PRODUCTION_USE|TB_LICENSE_SECRET|license portal|license check" \
    /var/log/thingsboard/thingsboard.log /var/log/thingsboard/thingsboard.out 2>/dev/null || true)
  if [ -n "$bad_log" ]; then
    echo "$bad_log" >&2
    die "Günlükte lisans veya 'Development mode' satırı bulundu!"
  fi
  log "Günlük kontrolü temiz: lisans ya da 'Development mode' satırı YOK."
  log "Kurulu paket: $(dpkg-query -W -f='${Package} ${Version}\n' thingsboard)"
}

run_under_lock() {
  case "$MODE" in
    --backup-only)
      ensure_downloads_and_prechecks
      backup_and_verify_44
      ;;
    --verify-only)
      verify_43_runtime
      ;;
    full|--full)
      ensure_downloads_and_prechecks
      backup_and_verify_44
      install_openjdk17
      install_43_and_db
      verify_43_runtime
      ;;
    *)
      die "Bilinmeyen seçenek: ${MODE} (--backup-only | --verify-only | full)"
      ;;
  esac
}

if [ "${TTYT_LOCK_HELD:-0}" = "1" ]; then
  run_under_lock
else
  TTYT_LOCK_HELD=1 flock "$LOCK_FILE" "$0" "$MODE"
fi
