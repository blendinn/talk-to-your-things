#!/usr/bin/env bash
SP=/mnt/c/Users/abdul/AppData/Local/Temp/claude/8e075286774f8e19/e819367d-f6b7-4dc0-a107-f4bba76d46b7/scratchpad
cd /opt/tbsrc/thingsboard || exit 1
python3 -I "$SP/tb-pomscan.py" pom.xml
echo "--- Central: org/thingsboard listing"
curl -s -m 20 https://repo1.maven.org/maven2/org/thingsboard/ | grep -o 'href="[^"]*"' | sed 's/href=//' | tr '\n' ' ' | head -c 900; echo
echo "--- retry repo.thingsboard.io"
curl -sS -m 15 -o /dev/null -w 'HTTP %{http_code}\n' https://repo.thingsboard.io/artifactory/libs-release-public/org/thingsboard/thingsboard/4.4.0.2/thingsboard-4.4.0.2.pom 2>&1 | tail -1
