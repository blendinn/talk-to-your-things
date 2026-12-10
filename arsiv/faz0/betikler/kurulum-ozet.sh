#!/usr/bin/env bash
# taban platform 4.4.0.2 kurulumu (WSL Ubuntu 24.04) -- oturumda uc ayri betikle yapilan adimlarin
# birlesik, tekrar uretilebilir ozeti.
# NOT: Bu birlesik betik oturumda oldugu gibi calistirilmadi; adimlar ayri ayri calistirildi ve dogrulandi.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
VER=4.4.0.2

# 1) Java: 4.4.0.2 jar'i Java 25 ile derlenmis (class file 69). Java 17 YETMEZ (UnsupportedClassVersionError).
apt-get update -qq
apt-get install -y -qq openjdk-25-jre-headless postgresql postgresql-contrib curl ca-certificates python3

# 2) Resmi paketi indir ve SHA-256'yi GitHub release metadata'siyla karsilastir
mkdir -p /opt/tbdl && cd /opt/tbdl
curl -fL --retry 3 -o thingsboard-$VER.deb \
  https://github.com/thingsboard/thingsboard/releases/download/v$VER/thingsboard-$VER.deb
actual=$(sha256sum thingsboard-$VER.deb | cut -d' ' -f1)
expected=$(curl -fsS https://api.github.com/repos/thingsboard/thingsboard/releases/tags/v$VER | python3 -c "
import sys, json
d = json.load(sys.stdin)
for a in d.get('assets', []):
    if a['name'] == 'thingsboard-$VER.deb':
        print((a.get('digest') or '').replace('sha256:', ''))")
[ "$actual" = "$expected" ] || { echo "SHA-256 uyusmuyor"; exit 1; }

# 3) Paketi kur, yerel PostgreSQL veritabani (rastgele parola) ve yapilandirma
apt-get install -y "./thingsboard-$VER.deb"
systemctl start postgresql
DBPW=$(openssl rand -hex 12)
sudo -u postgres psql -c "ALTER USER postgres WITH PASSWORD '$DBPW';"
sudo -u postgres psql -c "CREATE DATABASE thingsboard;"
cat >> /etc/thingsboard/conf/thingsboard.conf <<EOF
export DATABASE_TS_TYPE=sql
export SPRING_DATASOURCE_URL=jdbc:postgresql://localhost:5432/thingsboard
export SPRING_DATASOURCE_USERNAME=postgres
export SPRING_DATASOURCE_PASSWORD=$DBPW
export SQL_POSTGRES_TS_KV_PARTITIONING=MONTHS
export JAVA_OPTS="\$JAVA_OPTS -Xms512M -Xmx1536M"
# Uretici tarafindan belgelenmis anahtarsiz gelistirme modu (30 gun kumulatif calisma suresi, filigranli)
export NON_PRODUCTION_USE=true
# Kullanim istatistigi raporlamasi (anonim degil) kapali
export TB_ANONYMOUS_USAGE_REPORTING=false
EOF

# 4) Sema kurulumu. DIKKAT: --loadDemo 4.4'te kaldirildi; demo veri kurulum sihirbazindan yuklenir.
/usr/share/thingsboard/bin/install/install.sh
systemctl start thingsboard

# 5) Tarayicida http://localhost:8080 -> sistem yoneticisi hesabi olustur, "Set up a demo tenant" isaretli kalsin.
