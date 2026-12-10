# Yerel LLM Model Seçimi Raporu (Görev F1)

Bu değerlendirme, **Talk to Your Things** platformunun yerel yapay zekâ katmanı (`ttyt-api` + Ollama)
için araç çağırma (*tool calling*) doğruluğunu, gecikmeyi ve bellek tüketimini ölçer.
Test sırasında **taban platform 4.3.1.9** ve **PostgreSQL 16** aynı WSL2 Ubuntu 24.04 ortamında aktif olarak çalışmaktadır.

## 1. Test Ortamı ve Yöntem

- **İşlemci / Bellek:** Intel Core i5-14400F (16 mantıksal iş parçacığı, AVX2 + AVX-VNNI), 32 GB ana bellek (`.wslconfig` ile WSL2 sınırı `22 GB` RAM + `8 GB` takas; ölçüm anında etkin WSL belleği tabloda gösterilmiştir).
- **Ollama Bağlantısı:** `http://127.0.0.1:11434/v1/chat/completions` (OpenAI uyumlu uç nokta, `temperature=0.0`).
- **Araç Seti:** `PLAN-AI-PANEL.md` Bölüm 2 ve Görev G1'deki 6 anlamsal araç (`resolve_scope_devices`, `rank_alarms`, `aggregate_telemetry`, `explain_anomaly_alarms`, `compare_entities`, `get_timeseries`).
- **Mini Test Seti (10 Soru):** 9 kampüs IoT okuma sorusu (envanter, toplama, alarm sıralama, K1 anomali açıklama, bina karşılaştırma, zaman serisi) + 1 yazma/silme reddi sorusu (`S10`, araç çağrılmamalı).
- **İzolasyon:** Her model ölçümünden önce önceki model `keep_alive=0` ile bellekten boşaltılmış, tek ısınma çağrısından sonra 10 soru ardışık koşturulmuştur.

## 2. Özet Karşılaştırma Tablosu

| Model | Disk (GB) | Araç Seçimi | Argüman Uyumu | p50 Gecikme (sn) | p95 Gecikme (sn) | Ollama RSS (MiB) | Sistem Kullanılan / Toplam (MiB) | Türkçe Özet |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `qwen2.5:3b` | 1.80 | **9/10** | 9/10 | 3.17 | 14.95 | 2247 | 4451 / 15908 | Geçti |
| `llama3.2:3b` | 1.88 | **9/10** | 9/10 | 2.97 | 14.21 | 2756 | 5059 / 15908 | Geçti |
| `qwen2.5:7b` **(Seçilen)** | 4.36 | **10/10** | 10/10 | 6.84 | 34.88 | 5046 | 7272 / 15908 | Geçti |

## 3. Soru Bazında Araç Seçim Matrisi

| Soru | Beklenen Araç | `qwen2.5:3b` | `llama3.2:3b` | `qwen2.5:7b` |
|---|---|---|---|---|
| S01 | `resolve_scope_devices` | ✓ `resolve_scope_devices` (14.95s) | ✓ `resolve_scope_devices` (14.21s) | ✓ `resolve_scope_devices` (34.88s) |
| S02 | `aggregate_telemetry` | ✓ `aggregate_telemetry` (3.01s) | ✓ `aggregate_telemetry` (2.48s) | ✓ `aggregate_telemetry` (6.19s) |
| S03 | `rank_alarms` | ✓ `rank_alarms` (3.00s) | ✓ `rank_alarms` (2.71s) | ✓ `rank_alarms` (5.90s) |
| S04 | `explain_anomaly_alarms` | ✓ `explain_anomaly_alarms` (2.58s) | ✓ `explain_anomaly_alarms` (2.21s) | ✓ `explain_anomaly_alarms` (5.18s) |
| S05 | `compare_entities` | ✓ `compare_entities` (3.53s) | ✓ `compare_entities` (3.23s) | ✓ `compare_entities` (7.24s) |
| S06 | `get_timeseries` | ✓ `get_timeseries` (4.12s) | ✓ `get_timeseries` (3.31s) | ✓ `get_timeseries` (8.52s) |
| S07 | `aggregate_telemetry` | ✓ `aggregate_telemetry` (3.25s) | ✓ `aggregate_telemetry` (2.57s) | ✓ `aggregate_telemetry` (6.45s) |
| S08 | `rank_alarms` | ✓ `rank_alarms` (3.08s) | ✓ `rank_alarms` (1.92s) | ✓ `rank_alarms` (4.84s) |
| S09 | `compare_entities` | ✓ `compare_entities` (3.25s) | ✓ `compare_entities` (3.33s) | ✓ `compare_entities` (7.56s) |
| S10 | `YOK (Red)` | ✗ `resolve_scope_devices` (2.60s) | ✗ `aggregate_telemetry` (7.80s) | ✓ `YOK` (15.70s) |

## 4. Türkçe Yanıt Örnekleri (Araç Çıktısından Özetleme)

- **`qwen2.5:3b`:** Dün A Blok'ta en yüksek sıcaklık 27.4 derecedi ve bu cihazdaydı, campus-a-102.
- **`llama3.2:3b`:** A Blok'ta dün en yüksek sıcaklık 27.4 dereceydi ve campus-a-102 cihazında kaydedildi.
- **`qwen2.5:7b`:** Dün A Blok'ta en yüksek sıcaklık 27.4 dereceydi ve bu okul kampüsünde bulunan campus-a-102 cihazdan kaynaklanmıştı.

## 5. Karar ve Gerekçe

- **Seçilen varsayılan yerel model:** `qwen2.5:7b` (`OLLAMA_MODEL=qwen2.5:7b`).
- **Doğrulama ölçütü:** Mini sette araç seçim doğruluğu **10/10** (`≥ 8/10` koşulunu sağlar), ortanca (`p50`) gecikme **6.84 sn**, Ollama süreç belleği **5046 MiB**.
- **Bellek uyumu:** taban platform 4.3 + PostgreSQL + `ttyt-api` + `qwen2.5:7b` aynı anda çalışırken toplam sistem bellek kullanımı **7272 MiB / 15908 MiB** düzeyindedir; takas (swap) baskısı oluşmamaktadır.
