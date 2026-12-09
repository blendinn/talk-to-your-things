# Faz 4 -- Prometheus / Grafana sorguları (ThingsBoard 4.4.0.2'de bu kurulumda görülen metrik adlarıyla)

Metrik adları `/actuator/prometheus` çıktısından alındı. Sorguların kendisi bir Prometheus sunucusunda çalıştırılmadı;
aynı büyüklükler `platform_monitor.py` ile ThingsBoard'un kendi panosuna yazılıyor ve orada doğrulandı.

| Ne | PromQL |
|---|---|
| JVM işlemci kullanımı (çekirdek) | `process_cpu_usage * <mantıksal işlemci sayısı>` |
| Heap kullanımı (MB) | `sum(jvm_memory_used_bytes{area="heap"}) / 1e6` |
| GC duraklaması (ms/sn) | `rate(jvm_gc_pause_seconds_sum[1m]) * 1000` |
| Kural motoru verimi (ileti/sn) | `sum(rate(ruleEngine_Main_seconds_count{status="successful"}[1m]))` |
| Kural motoru hata oranı | `sum(rate(ruleEngine_Main_seconds_count{status=~"failed|timeout"}[1m]))` |
| Kural motoru ort. süre (ms) | `1000 * sum(rate(ruleEngine_Main_seconds_sum{status="successful"}[1m])) / sum(rate(ruleEngine_Main_seconds_count{status="successful"}[1m]))` |
| DB havuzu: etkin / bekleyen | `hikaricp_connections_active`, `hikaricp_connections_pending` |
| Canlı iş parçacığı | `jvm_threads_live_threads` |

Önerilen uyarılar: heap > %85 (5 dk), kural motoru ort. süre > 1000 ms (2 dk), `hikaricp_connections_pending > 0` (1 dk).
Not: `ruleEngine_*` serileri yalnızca `TB_QUEUE_RULE_ENGINE_PROMETHEUS_STATS_ENABLED=true` iken ve ilk ileti işlendikten sonra görünür.
