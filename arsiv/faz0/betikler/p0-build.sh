#!/usr/bin/env bash
# Phase 0, part A: JDK 25 + Maven 3.9.x, clone official rule-node-examples (release-4.4), build it.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
SP=/mnt/c/Users/abdul/AppData/Local/Temp/claude/8e075286774f8e19/e819367d-f6b7-4dc0-a107-f4bba76d46b7/scratchpad
LOG=$SP/p0-build.log
T0=$(date +%s)
step() { echo "### $1   (t+$(( $(date +%s) - T0 ))s)"; }

step "1/4 apt: openjdk-25-jdk-headless (+git, curl)"
apt-get update -qq
apt-get install -y -qq openjdk-25-jdk-headless git curl ca-certificates >/dev/null
export JAVA_HOME=/usr/lib/jvm/java-25-openjdk-amd64
"$JAVA_HOME/bin/javac" -version 2>&1

step "2/4 Maven 3.9.16 official binary (sha512 from downloads.apache.org)"
MVN_VER=3.9.16
DL=/opt/tools-dl
mkdir -p "$DL" && cd "$DL"
TARBALL=apache-maven-$MVN_VER-bin.tar.gz
if [ ! -s "$TARBALL" ]; then
  curl -fsSLO "https://dlcdn.apache.org/maven/maven-3/$MVN_VER/binaries/$TARBALL"
fi
curl -fsSL -o "$TARBALL.sha512" "https://downloads.apache.org/maven/maven-3/$MVN_VER/binaries/$TARBALL.sha512"
expected=$(cut -d' ' -f1 "$TARBALL.sha512" | tr -d '[:space:]')
actual=$(sha512sum "$TARBALL" | cut -d' ' -f1)
echo "expected: ${expected:0:32}..."
echo "actual  : ${actual:0:32}..."
if [ "$expected" != "$actual" ]; then echo "!!! SHA-512 MISMATCH - aborting"; exit 1; fi
tar -xzf "$TARBALL" -C /opt
ln -sfn "/opt/apache-maven-$MVN_VER" /opt/maven
export PATH=/opt/maven/bin:$PATH
mvn -version 2>&1 | head -4

step "3/4 clone thingsboard/rule-node-examples @ release-4.4"
mkdir -p /opt/tbsrc && cd /opt/tbsrc
if [ ! -d rule-node-examples/.git ]; then
  git clone --depth 1 --branch release-4.4 https://github.com/thingsboard/rule-node-examples.git rule-node-examples 2>&1 | tail -2
fi
cd rule-node-examples
git log -1 --format='%h %cd %s' --date=short

step "4/4 mvn clean install (unit tests + enforcer + license-header check)"
B0=$(date +%s)
if ! mvn -B -ntp clean install > "$LOG" 2>&1; then
  echo "!!! BUILD FAILED - last 80 log lines:"; tail -80 "$LOG"; exit 1
fi
echo "maven build wall time: $(( $(date +%s) - B0 ))s"
grep -E 'Tests run:|Total time|BUILD|Building jar|license' "$LOG" | tail -12
ls -l target/*.jar
echo "m2 repo size: $(du -sh /root/.m2 2>/dev/null | cut -f1)"
echo "### done   (t+$(( $(date +%s) - T0 ))s)"
