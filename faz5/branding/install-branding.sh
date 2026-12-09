#!/usr/bin/env bash
# Talk to Your Things -- arayüz markalama kurulumu (Faz C1 & Faz 5 yedek katmanı).
#
# Varsayılan davranış (C1): 4.3 ui-ngx kaynağından yama setiyle tam üretim derlemesi yapan
# `ui/build-ui.sh --install` betiğini çağırır.
#
# Yedek (fallback) katman: Node/Angular derlemesinin yapılamadığı bir ortamda `--fallback` bayrağıyla
# doğrudan kurulu `thingsboard.jar` içinden çıkarılan `public/` dosyaları üzerinde sekme başlığı,
# logolar, çeviri ve statik `/ttyt-docs/` katmanını uygular.
#
# Kullanım (WSL, root):
#   bash faz5/branding/install-branding.sh              # C1 tam derleme ve kurulum (önerilen)
#   bash faz5/branding/install-branding.sh --fallback   # derlemesiz yedek katman kurulumu (4.3 uyumlu)
#   bash faz5/branding/install-branding.sh --uninstall  # katmanı kaldırır
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
UI_DIR="$ROOT/ui"
OVER=/usr/share/thingsboard/conf/public
JAR=/usr/share/thingsboard/bin/thingsboard.jar
EXTRACT_43=/opt/tbsrc/ui-extract-43

case "${1:-}" in
  --uninstall)
    exec bash "$UI_DIR/build-ui.sh" --uninstall
    ;;
  --fallback)
    echo "Fallback (derlemesiz) katman kipi çalıştırılıyor..."
    if [ ! -d "$EXTRACT_43/BOOT-INF/classes/public" ]; then
      mkdir -p "$EXTRACT_43"
      (cd "$EXTRACT_43" && jar xf "$JAR" BOOT-INF/classes/public)
    fi
    PUB_SRC="$EXTRACT_43/BOOT-INF/classes/public"
    mkdir -p "$OVER/assets/locale" "$OVER/ttyt-docs" "$OVER/static/ttyt-docs"
    cp "$UI_DIR/assets/"*.svg "$OVER/assets/"
    cp "$UI_DIR/assets/favicon.ico" "$OVER/thingsboard.ico"
    cp "$UI_DIR/assets/favicon.ico" "$OVER/favicon.ico"
    cp -r "$UI_DIR/docs/"* "$OVER/ttyt-docs/"
    cp -r "$UI_DIR/docs/"* "$OVER/static/ttyt-docs/"
    python3 "$ROOT/faz5/locale/merge_tr.py" --43 --rebrand --locale-dir "$PUB_SRC/assets/locale" --out-dir "$OVER/assets/locale"

    python3 - "$PUB_SRC" "$OVER" <<'PY'
import glob, gzip, os, re, sys
src_dir, dst_dir = sys.argv[1], sys.argv[2]

fallback_css = """
:root { --tb-brand: #0f766e; }
body { background-color: #f1f5f9 !important; color: #0f172a; font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
mat-sidenav.tb-site-sidenav { background: linear-gradient(180deg, #0f172a 0%, #111c33 100%) !important; }
.tb-primary-toolbar { background: linear-gradient(90deg, #0f172a 0%, #112a38 65%, #134e4a 100%) !important; color: #f8fafc !important; }
.tb-login-content { background: linear-gradient(145deg, #0b1120 0%, #0f172a 55%, #112236 100%) !important; }
.tb-side-menu a[href*="/edge"], .tb-side-menu a[href*="/otaUpdates"], .tb-side-menu a[href*="/vc"],
.tb-side-menu a[href*="/mobile-center"], .tb-side-menu a[href*="/gateways"], .tb-side-menu a[href*="/iot-hub"],
.tb-side-menu a[href*="/settings/trendz"] { display: none !important; }
a:focus-visible, button:focus-visible { outline: 2px solid #0f766e; outline-offset: 2px; }
"""
os.makedirs(os.path.join(dst_dir, "assets"), exist_ok=True)
open(os.path.join(dst_dir, "assets", "ttyt-fallback.css"), "w", encoding="utf-8").write(fallback_css.strip() + "\n")

idx = open(os.path.join(src_dir, "index.html"), encoding="utf-8").read()
idx = idx.replace("<title>ThingsBoard</title>", "<title>Talk to Your Things</title>")
idx = idx.replace('<link rel="icon" type="image/x-icon" href="thingsboard.ico">',
                  '<link rel="icon" type="image/svg+xml" href="assets/favicon.svg"><link rel="stylesheet" href="assets/ttyt-fallback.css">')
open(os.path.join(dst_dir, "index.html"), "w", encoding="utf-8").write(idx)

patched = 0
for path in glob.glob(os.path.join(src_dir, "*.js")):
    text = open(path, encoding="utf-8").read()
    orig = text
    text = text.replace('appTitle:"ThingsBoard"', 'appTitle:"Talk to Your Things"')
    text = re.sub(r'Powered by <a[^>]*>ThingsBoard[^<]*</a>', '<a href="/static/ttyt-docs/index.html" target="_blank" rel="noopener">Talk to Your Things</a>', text)
    text = text.replace("https://thingsboard.io/docs", "/static/ttyt-docs/index.html")
    text = text.replace("Copyright © ", "© Talk to Your Things · ")
    text = text.replace("The ThingsBoard Authors", "")
    if text != orig:
        out = os.path.join(dst_dir, os.path.basename(path))
        open(out, "w", encoding="utf-8").write(text)
        patched += 1
assert patched >= 1, "Hiçbir JS paketi yamalanamadı!"
print(f"Fallback katman yamalandı ({patched} JS dosyası).")
PY
    if [ -x /opt/tbsrc/nodejs/node/bin/node ]; then
      /opt/tbsrc/nodejs/node/bin/node - "$OVER" <<'JS'
const fs = require('node:fs'), path = require('node:path'), zlib = require('node:zlib');
const exts = new Set(['.js', '.css', '.html', '.svg', '.json', '.ico']);
function walk(d) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) walk(p);
    else if (exts.has(path.extname(e.name).toLowerCase())) {
      const b = fs.readFileSync(p);
      fs.writeFileSync(p + '.gz', zlib.gzipSync(b, { level: 9 }));
      fs.writeFileSync(p + '.br', zlib.brotliCompressSync(b, { params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 10 } }));
    }
  }
}
walk(process.argv[2]);
JS
    else
      python3 -c 'import glob,gzip,os
for r,_,fs in os.walk("/usr/share/thingsboard/conf/public"):
  for f in fs:
    if os.path.splitext(f)[1].lower() in {".js",".css",".html",".svg",".json",".ico"}:
      p=os.path.join(r,f); open(p+".gz","wb").write(gzip.compress(open(p,"rb").read(),9))'
    fi
    chown -R thingsboard:thingsboard "$OVER"
    flock /tmp/ttyt-tb.lock systemctl restart thingsboard
    echo "Fallback katman kuruldu: $OVER"
    ;;
  "")
    exec bash "$UI_DIR/build-ui.sh" --install
    ;;
  *)
    echo "Kullanım: bash install-branding.sh [--fallback | --uninstall]" >&2
    exit 1
    ;;
esac
