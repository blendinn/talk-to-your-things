#!/usr/bin/env bash
# Talk to Your Things -- Görev C1 kendi arayüz paketimiz (yama seti ile 4.3 ui-ngx derlemesi).
#
# Arayüzün 384 bin satırlık kaynağı depoya konmaz. Bu betik:
#   1. /opt/tbsrc/thingsboard-4.3/ui-ngx klasörünü geçici çalışma dizinine (/opt/tbsrc/ui-build/work) senkronlar
#      (node_modules önbelleğini koruyarak kaynağı her çalıştırmada sıfırlar).
#   2. ui/patches/*.patch altındaki yamaları sırayla uygular, ui/assets/* logolarını, yerel Inter/Manrope
#      WOFF2 yazı tiplerini ve 4.3 Türkçe/İngilizce marka çevirilerini (faz5/locale/merge_tr.py --43 --rebrand) yerleştirir.
#   3. Angular üretim derlemesini (ng build --configuration production) ve ön sıkıştırmayı (compress-build.js) çalıştırır.
#   4. --install verildiğinde çıktıyı /usr/share/thingsboard/conf/public/ klasörüne yazar, nginx /ttyt-docs/ ayarını
#      günceller ve flock /tmp/ttyt-tb.lock kilidi altında ThingsBoard servisini yeniden başlatıp doğrular.
#
# Kullanım (WSL, root):
#   bash ui/build-ui.sh              # yalnızca derler
#   bash ui/build-ui.sh --install    # derler ve /usr/share/thingsboard/conf/public/ altına kurar
#   bash ui/build-ui.sh --uninstall  # katmanı kaldırır ve servisi yeniden başlatır
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
SRC_UI=/opt/tbsrc/thingsboard-4.3/ui-ngx
BUILD_ROOT=/opt/tbsrc/ui-build
WORK="$BUILD_ROOT/work"
DIST="$WORK/target/generated-resources/public"
OVER=/usr/share/thingsboard/conf/public
BACKUP_DIR=/opt/ttyt-yedek/C1
NODE_BIN=/opt/tbsrc/nodejs/node/bin
YARN_JS=/opt/tbsrc/nodejs/yarn/bin/yarn.js
FONTS_DL=/opt/tbsrc/fonts-dl

MODE="${1:-build}"

wait_tb_http() {
  local code="000"
  for _ in $(seq 1 60); do
    code=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8080/login || true)
    if [ "$code" = "200" ]; then
      echo "ThingsBoard hazır (HTTP 200)."
      return 0
    fi
    sleep 3
  done
  echo "HATA: ThingsBoard /login 180 sn içinde HTTP 200 dönmedi (son kod: $code)" >&2
  return 1
}

restart_tb_locked() {
  echo "ThingsBoard yeniden başlatılıyor (flock /tmp/ttyt-tb.lock)..."
  flock /tmp/ttyt-tb.lock bash -c '
    systemctl restart thingsboard
    for _ in $(seq 1 60); do
      code=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8080/login || true)
      [ "$code" = "200" ] && exit 0
      sleep 3
    done
    exit 1
  '
  echo "ThingsBoard yeniden başlatıldı ve doğrulandı."
}

if [ "$MODE" = "--uninstall" ]; then
  if [ -d "$OVER" ]; then
    mkdir -p "$BACKUP_DIR"
    rm -rf "$BACKUP_DIR/public.son-kaldirilan"
    cp -a "$OVER" "$BACKUP_DIR/public.son-kaldirilan"
    rm -rf "$OVER"
    echo "Katman kaldırıldı: $OVER (yedek: $BACKUP_DIR/public.son-kaldirilan)"
    restart_tb_locked
  else
    echo "Kaldırılacak katman yok: $OVER zaten mevcut değil."
  fi
  exit 0
fi

if [ "$MODE" != "build" ] && [ "$MODE" != "--install" ]; then
  echo "Kullanım: bash ui/build-ui.sh [--install | --uninstall]" >&2
  exit 1
fi

[ -d "$SRC_UI/src" ] || { echo "HATA: 4.3 ui-ngx kaynağı bulunamadı: $SRC_UI" >&2; exit 1; }

echo "[1/5] Node.js, Yarn ve yerel yazı tipi paketleri kontrol ediliyor..."
bash "$HERE/setup-node.sh"
export PATH="$NODE_BIN:$PATH"

echo "[2/5] Geçici derleme ağacı sıfırlanıyor: $WORK"
mkdir -p "$WORK"
rsync -a --delete \
  --exclude '/node_modules' \
  --exclude '/.angular' \
  --exclude '/target' \
  "$SRC_UI/" "$WORK/"

cd "$WORK"
if [ ! -f "$WORK/node_modules/@angular/cli/bin/ng.js" ]; then
  echo "      node_modules kuruluyor (yarn install --frozen-lockfile)..."
  node "$YARN_JS" install --frozen-lockfile --ignore-scripts --network-timeout 600000
  node "$WORK/node_modules/.bin/patch-package" --error-on-fail
fi

echo "[3/5] Yamalar, marka varlıkları, yazı tipleri ve 4.3 çevirileri uygulanıyor..."
for p in "$HERE"/patches/*.patch; do
  echo "      yama: $(basename "$p")"
  patch -p1 --batch --forward --silent < "$p"
done

cp "$HERE/assets/"*.svg "$WORK/src/assets/"
cp "$HERE/assets/favicon.ico" "$WORK/src/thingsboard.ico"

mkdir -p "$WORK/src/assets/fonts"
cp "$FONTS_DL/inter/package/files/inter-latin-ext-wght-normal.woff2" "$WORK/src/assets/fonts/"
cp "$FONTS_DL/inter/package/files/inter-latin-wght-normal.woff2" "$WORK/src/assets/fonts/"
cp "$FONTS_DL/manrope/package/files/manrope-latin-ext-wght-normal.woff2" "$WORK/src/assets/fonts/"
cp "$FONTS_DL/manrope/package/files/manrope-latin-wght-normal.woff2" "$WORK/src/assets/fonts/"

python3 "$ROOT/faz5/locale/merge_tr.py" --43 --rebrand --out-dir "$WORK/src/assets/locale"

echo "[4/5] Angular üretim paketi derleniyor (ng build --configuration production)..."
T0=$(date +%s)
rm -rf "$DIST"
node --max_old_space_size=6144 "$WORK/node_modules/@angular/cli/bin/ng.js" build --configuration production
mkdir -p "$DIST/ttyt-docs" "$DIST/static/ttyt-docs"
cp -r "$HERE/docs/"* "$DIST/ttyt-docs/"
cp -r "$HERE/docs/"* "$DIST/static/ttyt-docs/"
cp "$HERE/assets/favicon.ico" "$DIST/favicon.ico"
node "$WORK/compress-build.js"
# compress-build.js 10 KB altındaki veya sıkışınca büyüyen dosyaları atladığından,
# thingsboard.jar içindeki eski .br/.gz kopyalarının (ör. logo SVG'leri) sızmaması için
# küçük katman dosyalarının da .br ve .gz eşlenikleri üretilir:
node - "$DIST" <<'JS'
const fs = require('node:fs');
const path = require('node:path');
const zlib = require('node:zlib');
const dist = process.argv[2];
const exts = new Set(['.svg', '.html', '.json', '.css', '.js', '.ico']);
function walk(dir) {
  for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, ent.name);
    if (ent.isDirectory()) {
      walk(full);
    } else if (exts.has(path.extname(ent.name).toLowerCase())) {
      const buf = fs.readFileSync(full);
      if (!fs.existsSync(full + '.br')) {
        fs.writeFileSync(full + '.br', zlib.brotliCompressSync(buf, {
          params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 10 }
        }));
      }
      if (!fs.existsSync(full + '.gz')) {
        fs.writeFileSync(full + '.gz', zlib.gzipSync(buf, { level: 9 }));
      }
    }
  }
}
walk(dist);
JS
echo "      Derleme tamamlandı ($(( $(date +%s) - T0 )) sn): $DIST"

if [ "$MODE" = "--install" ]; then
  echo "[5/5] /usr/share/thingsboard/conf/public/ katmanına kuruluyor..."
  mkdir -p "$BACKUP_DIR"
  if [ -d "$OVER" ] && [ ! -d "$BACKUP_DIR/public.oncesi" ]; then
    cp -a "$OVER" "$BACKUP_DIR/public.oncesi"
  fi
  mkdir -p /usr/share/thingsboard/conf
  rm -rf "${OVER}.yeni"
  cp -a "$DIST" "${OVER}.yeni"
  chown -R thingsboard:thingsboard "${OVER}.yeni"
  rm -rf "$OVER"
  mv "${OVER}.yeni" "$OVER"

  if [ -f "$ROOT/ops/nginx-ttyt.conf" ] && [ -d /etc/nginx/conf.d ]; then
    cp "$ROOT/ops/nginx-ttyt.conf" /etc/nginx/conf.d/ttyt.conf
    if nginx -t >/dev/null 2>&1 && systemctl is-active --quiet nginx; then
      systemctl restart nginx
      echo "      nginx (/ttyt-docs/) yeniden başlatıldı."
    fi
  fi

  restart_tb_locked
  echo "Kurulum tamamlandı: $OVER"
else
  echo "[5/5] Yalnızca derleme yapıldı (--install verilmedi). Çıktı: $DIST"
fi
