#!/usr/bin/env bash
# Shallow, read-only analysis clone of taban platform v4.4.0.2 inside WSL (ext4, no Windows path-length limit).
set -euo pipefail
command -v git >/dev/null 2>&1 || { apt-get update -qq && apt-get install -y -qq git >/dev/null; }
mkdir -p /opt/tbsrc
cd /opt/tbsrc
if [ ! -d thingsboard/.git ]; then
  git clone --depth 1 --branch v4.4.0.2 https://github.com/thingsboard/thingsboard.git thingsboard 2>&1 | tail -3
fi
cd thingsboard
echo "HEAD: $(git log -1 --format='%H %cd' --date=short)"
echo "tracked files: $(git ls-files | wc -l)"
echo "size on disk: $(du -sh . | cut -f1)"
echo "--- top-level"
ls -1
echo "--- second level (dirs only)"
for d in application common dao edqs integration migrator monitoring msa netty-mqtt packaging report rest-client rule-engine tools transport ui-ngx; do
  echo "[$d] $(ls -1 $d | tr '\n' ' ')"
done
