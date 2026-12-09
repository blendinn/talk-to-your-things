## Deney 3: calculated field yoklama aralığı 1000 ms -> 100 ms (TB_QUEUE_CF_POLL_INTERVAL_MS), 20 cihaz

### Koşular

| yol | cihaz | hedef ileti/sn | cihaz başına | ham kayıt | türev kayıt | ham p50 / p99 (ms) | türev p50 / p95 / p99 (ms) | WS ham / türev | birikim (sn) | TB çekirdek | diğer çekirdek | üreteç çekirdek | CPU-ms/ileti | dışlanan | kaldırdı |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:--:|
| cf (K0 calculated field) | 20 | 50 | 2.5 | 100.0% | 100.0% | 96 / 169 | 202 / 275 / 339 | 100.0% / 100.0% | 0.0 | 0.47 | 0.00 | 0.03 | 9.36 | 11 | ✓ |
| cf (K0 calculated field) | 20 | 100 | 5.0 | 100.0% | 99.7% | 125 / 711 | 236 / 356 / 876 | 100.0% / 99.7% | 0.0 | 0.56 | 0.00 | 0.06 | 5.60 | 27 | ✓ |
| cf (K0 calculated field) | 20 | 200 | 10.0 | 100.0% | 99.7% | 146 / 200 | 255 / 332 / 384 | 100.0% / 99.7% | 0.0 | 0.63 | 0.00 | 0.11 | 3.15 | 86 | ✓ |
| cf (K0 calculated field) | 20 | 400 | 20.0 | 100.0% | 85.5% | 146 / 200 | (1001) / (3070) / (3650) | 97.2% / 82.0% | 0.0 | 0.93 | 0.22 | 0.22 | 2.31 | 486 | ✗ |
| cf (K0 calculated field) | 20 | 800 | 40.0 | 100.0% | 79.9% | 138 / 200 | (10838) / (28595) / (30230) | 100.0% / 78.1% | 44.6 | 0.98 | 0.03 | 0.37 | 1.22 | 10220 | ✗ |
