#!/usr/bin/env bash
echo "--- services"; systemctl is-active thingsboard postgresql
echo "--- http"; curl -s -o /dev/null -w '%{http_code}\n' http://localhost:8080/login || true
echo "--- extensions dir"; ls -la /usr/share/thingsboard/extensions 2>&1 | head
echo "--- java/mvn present?"; command -v java javac mvn || true; java -version 2>&1 | head -1
echo "--- apt candidates"; apt-cache policy openjdk-25-jdk-headless maven 2>/dev/null | grep -E '^[a-z]|Candidate'
echo "--- disk/mem"; df -h / | tail -1; free -m | sed -n 2p
echo "--- how the launcher finds extensions"
grep -rn -i -E 'loader\.path|extensions' /usr/share/thingsboard/bin/*.conf /usr/share/thingsboard/conf/thingsboard.conf /usr/lib/systemd/system/thingsboard.service /etc/systemd/system/thingsboard.service 2>/dev/null | head -8
ls /usr/share/thingsboard/bin | head -20
echo "--- tb-server start script"
grep -n -i -E 'extensions|loader|java ' /usr/share/thingsboard/bin/*.sh 2>/dev/null | head -10
echo "--- component_descriptor sample (before)"
sudo -u postgres psql -d thingsboard -At -c "select count(*) from component_descriptor" 2>&1 | head -2
