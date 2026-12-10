#!/usr/bin/env bash
# Birleştirilmiş Türkçe çeviriyi arayüze kurar: çekirdek jar'a dokunmadan conf/public katmanıyla (bkz. ../branding/README.md).
#   kurulum :  bash install-locale.sh            (WSL, root; önce python3 merge_tr.py çalışmış olmalı)
#   kaldırma:  bash install-locale.sh --uninstall
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
DEST=/usr/share/thingsboard/conf/public/assets/locale
if [ "${1:-}" = "--uninstall" ]; then
  rm -f "$DEST/locale.constant-tr_TR.json" "$DEST/locale.constant-tr_TR.json.gz"; rmdir "$DEST" 2>/dev/null || true
  echo "Türkçe katman kaldırıldı (tarayıcıda Ctrl+F5)"; exit 0
fi
[ -s "$HERE/merged/locale.constant-tr_TR.json" ] || { echo "önce: python3 merge_tr.py"; exit 1; }
python3 -c "import json,sys; json.load(open(sys.argv[1], encoding='utf-8'))" "$HERE/merged/locale.constant-tr_TR.json"
mkdir -p "$DEST"
cp "$HERE/merged/locale.constant-tr_TR.json" "$DEST/locale.constant-tr_TR.json"
echo "kuruldu: $DEST/locale.constant-tr_TR.json  ($(wc -c < "$DEST/locale.constant-tr_TR.json") bayt). Tarayıcıda Ctrl+F5."
