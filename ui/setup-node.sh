#!/usr/bin/env bash
# Talk to Your Things -- arayüz derlemesi için Node.js 22, Yarn 1.22.22 ve yerel WOFF2 yazı tipleri (WSL, root).
# Yalnızca npm kayıt deposundan (registry.npmjs.org) iner:
#   - Node ikilisi: `node-linux-x64`
#   - Yarn: `yarn@1.22.22`
#   - Yazı tipleri: `@fontsource-variable/inter`, `@fontsource-variable/manrope`
# Sistem paketlerine dokunmaz; her şey /opt/tbsrc/{nodejs,fonts-dl} altında kalır. Tekrar çalıştırılabilir.
set -euo pipefail

DEST=/opt/tbsrc/nodejs
FONTS_DEST=/opt/tbsrc/fonts-dl
NODE_MAJOR=22
YARN_VER=1.22.22

mkdir -p "$DEST" "$FONTS_DEST"
cd "$DEST"

if [ ! -x "$DEST/node/bin/node" ]; then
  META=$(curl -fsS https://registry.npmjs.org/node-linux-x64)
  VER=$(printf '%s' "$META" | python3 -c "
import sys, json
d = json.load(sys.stdin)
v = [x for x in d['versions'] if x.startswith('$NODE_MAJOR.') and '-' not in x]
v.sort(key=lambda s: [int(p) for p in s.split('.')])
print(v[-1])")
  URL=$(printf '%s' "$META" | python3 -c "
import sys, json
print(json.load(sys.stdin)['versions']['$VER']['dist']['tarball'])")
  echo "node $VER indiriliyor: $URL"
  curl -fsS -o node.tgz "$URL"
  rm -rf package node && tar xzf node.tgz && mv package node && rm -f node.tgz
fi

if [ ! -f "$DEST/yarn/bin/yarn.js" ]; then
  URL=$(curl -fsS "https://registry.npmjs.org/yarn/$YARN_VER" | python3 -c "
import sys, json
print(json.load(sys.stdin)['dist']['tarball'])")
  echo "yarn $YARN_VER indiriliyor: $URL"
  curl -fsS -o yarn.tgz "$URL"
  rm -rf package yarn && tar xzf yarn.tgz && mv package yarn && rm -f yarn.tgz
fi

fetch_font_pkg() {
  local slug="$1" pkg="$2"
  if [ ! -d "$FONTS_DEST/$slug/package/files" ]; then
    local url
    url=$(curl -fsS "https://registry.npmjs.org/$pkg/latest" | python3 -c "import sys, json; print(json.load(sys.stdin)['dist']['tarball'])")
    echo "$pkg indiriliyor: $url"
    mkdir -p "$FONTS_DEST/$slug"
    curl -fsS -o "$FONTS_DEST/$slug.tgz" "$url"
    tar xzf "$FONTS_DEST/$slug.tgz" -C "$FONTS_DEST/$slug"
  fi
}

fetch_font_pkg "inter" "@fontsource-variable/inter"
fetch_font_pkg "manrope" "@fontsource-variable/manrope"

export PATH="$DEST/node/bin:$PATH"
echo "node: $(node -v) | yarn: $(node "$DEST/yarn/bin/yarn.js" -v)"
