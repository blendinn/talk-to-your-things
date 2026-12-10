#!/usr/bin/env bash
# Faz 4 -- Ölçüm sonuçlarını açıklayan taban platform ayarlarını (yml varsayılanları + thingsboard.conf geçersiz kılmaları) döker.
# Kullanım (WSL, root):  bash dump_config.sh > results/platform-config.txt
YML=/usr/share/thingsboard/conf/thingsboard.yml
CONF=/etc/thingsboard/conf/thingsboard.conf
echo "# taban platform $(ls /usr/share/thingsboard/bin/thingsboard*.jar 2>/dev/null | head -1 | xargs -r basename)"
echo "# $(date -Is)"
echo
echo "## Makine"
echo "mantıksal işlemci: $(nproc)"; free -m | awk 'NR==2{print "bellek (WSL görünen): " $2 " MB"}'
echo "java: $(java -version 2>&1 | head -1)"
ps -o args= -C java | tr ' ' '\n' | grep -E '^-X(m[sx]|ss)|^-XX:\+Use' | tr '\n' ' '; echo
echo
echo "## thingsboard.conf geçersiz kılmaları (parola gizli)"
grep -E '^export ' "$CONF" | grep -v -i -E 'pass|secret|token' || true
echo
echo "## SQL zaman serisi toplu yazma (gecikme tabanını belirler)"
grep -n -E 'batch_size|batch_max_delay|batch_threads|stats_print_interval_ms|ts_key_value_partitioning|dedicated' "$YML" | head -20
echo
echo "## Kural motoru kuyruğu 'Main' ve tüketici"
grep -n -E 'poll-interval|pack-processing-timeout|topic: "\$\{TB_QUEUE_RE_MAIN_TOPIC|TB_QUEUE_RE_MAIN_(SUBMIT|PROCESSING|POLL|PACK|CONSUMER)|rule-engine:|thread_pool_size|TB_RULE_ENGINE_' "$YML" | head -30
echo
echo "## WebSocket"
grep -n -E 'max_queue_per_ws_session|send_timeout|ping_timeout|max_entities|auth_timeout' "$YML" | head -10
echo
echo "## MQTT taşıma"
grep -n -E 'MQTT_(BOSS|WORKER|NETTY|MAX|SO_|SSL_ENABLED)|netty:|max_payload_size|so_keep_alive|bind_port' "$YML" | head -20
echo
echo "## Calculated field işleme"
grep -n -E 'calculated_fields:|calculated-fields|TB_CALCULATED|CF_' "$YML" | head -30
echo
echo "## Veritabanı bağlantı havuzu"
grep -n -E 'maximumPoolSize|SPRING_DATASOURCE_MAXIMUM_POOL_SIZE|MAXIMUM_POOL' "$YML" | head -5
