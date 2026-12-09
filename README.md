# Talk to Your Things — Doğal Dilde Konuşulan IoT Platformu (Capstone Projesi)

**Talk to Your Things**, ThingsBoard CE 4.3 (Apache 2.0) tabanlı bir IoT platformu üzerine anomali tespiti, çok cihazlı akıllı kampüs yönetimi, öz-gözlemlenebilirlik, ürünleştirme katmanı ve yerel yapay zekâyla doğal dilde sorgu ekleyen bir üniversite bitirme (capstone) çalışmasıdır. Çekirdek paket değiştirilmeden kurulur; özelleştirmeler kendi kural düğümlerimiz (`com.ttyt` paketi), arayüz yama seti, yapılandırma ve `ttyt-api` servisiyle yapılır. Platform içi kodsuz istatistiksel taban çizgisi **Kademe 0** (`calculated field` + TBEL z-skoru ve donma kuralı) ile özel Java kural düğümü **Kademe 1** (RLS mevsimsel harmonik/`hat` tabanı + CUSUM) aynı etiketli veri setleri ve uçtan uca yük deneyleriyle (`50` koşu, `~2,25 milyon` ileti) karşılaştırılmıştır: kampüs verisinde 10 tohumda K1 F1 `0,55` (%95 GA `[0,43; 0,66]`) ↔ K0 `0,11`; yük testinde K1 `6.400 ileti/sn` eksiksiz akış ve `264 ms` ortanca gecikme ↔ K0 `200 ileti/sn` sınır. Yapay zekâ katmanı (`ttyt-api` + yerel Ollama `gemma4:12b`, ekran kartında) panoya gömülü **"Sor"** (doğal dil soru-cevap, salt okunur araçlar; 101 soruda 101 doğru, ortanca `3,3 sn`), **"Ara"** (doğal dil → doğrulanmış varlık süzgeci; 15 cümlede 14 birebir, ortanca `1,8 sn`), K1 alarmlarına **AI açıklaması** (alarm yorumu + Telegram) ve haftalık rapora **AI özeti** sağlar. Veriler sentetiktir; ayrıntılı bulgular ve sınırlar [`docs/bitirme-raporu.md`](docs/bitirme-raporu.md) dosyasındadır.

> **Atıf:** Bu ürün ThingsBoard CE 4.3 (Apache 2.0) tabanlıdır. Ayrıntı için aşağıdaki [Lisans ve Atıf](#lisans-ve-atıf) bölümüne, [`LICENSE`](LICENSE) ve [`NOTICE`](NOTICE) dosyalarına bakın.

---

## Mimari Şema

```mermaid
flowchart TB
    subgraph Kampus["Akıllı Kampüs Kiti (Faz 3)"]
        Cihazlar["12 Kampüs Cihazı + Yük/Test Cihazları (MQTT / HTTP Telemetri)"]
        Varliklar["Varlık Hiyerarşisi: Kampüs -> A Blok, B Blok, Yurt"]
        Pano["Akıllı Kampüs ve Platform İzleme Panoları + Özel Widget (anomaly_timeline.js)"]
    end

    subgraph TBCore["Platform Çekirdeği: ThingsBoard CE 4.3.1.9, Apache 2.0 (WSL2 Ubuntu, PostgreSQL, OpenJDK 17)"]
        Ingest["Aktarım Katmanı (HTTP / MQTT / WebSocket)"]
        RuleEngine["Kural Motoru (Rule Engine)"]
        CF["Calculated Fields Motoru — K0 (TBEL Z-Skoru + Donma, Toplam ve Alarm Kuralları)"]
        REST["REST API ve WebSocket Abonelikleri"]
        Actuator["Metrik Ucu (/actuator/prometheus)"]
    end

    subgraph Extensions["extensions/ Kendi Kural Düğümlerimiz (JAR, com.ttyt)"]
        K1Node["anomaly-node.jar — com.ttyt.rule.analytics.AnomalyDetectionNode (RLS Harmonik / Hat + CUSUM)"]
        TgNode["telegram-node.jar — com.ttyt.rule.notification.TelegramNode (Bot API sendMessage + Hız Sınırı)"]
    end

    subgraph PublicOverlay["conf/public/ Arayüz Katmanı (Faz 5)"]
        Branding["Marka Katmanı: Talk to Your Things Başlığı ve SVG Logolar"]
        LocaleTR["Türkçe Yerelleştirme ve Arayüz Yama Seti (ui/patches; kurulu kapsam %98,8)"]
    end

    subgraph Obs["Gözlemlenebilirlik Hattı (Faz 4)"]
        PromMon["Prometheus İzleyici (platform_monitor.py, 5 sn aralık)"]
        PromSrv["Prometheus Sunucusu (localhost:9090)"]
    end

    subgraph AIPanel["Yapay Zekâ Katmanı (ttyt-api, nginx /ai/ arkasında)"]
        SorWidget["Panoya Gömülü Sor ve Ara Widget'ları (Saf DOM/SVG)"]
        FastAPI["FastAPI ttyt-api (JWT İletimi, Salt Okunur Araçlar, Süzgeç Doğrulama, Alarm Açıklaması, Rapor Özeti)"]
        Ollama["Ollama (Windows, ekran kartı): gemma4:12b; bge-m3 gömme (işlemci, isteğe bağlı)"]
    end

    Cihazlar --> |"Telemetri"| Ingest
    Ingest --> RuleEngine
    Ingest --> CF
    RuleEngine <--> K1Node
    RuleEngine --> TgNode
    K1Node --> |"k1_zscore, anomali bayrakları"| CF
    Varliklar --- CF
    PublicOverlay --> |"LOADER_PATH statik ve çeviri katmanı"| REST
    REST --> Pano
    Actuator --> |"JVM, GC, Hikari, Rule Engine serileri"| PromMon
    PromMon --> |"tb-platform-monitor telemetrisi"| Ingest
    Actuator --> PromSrv

    Pano --> |"Kullanıcı sorusu + JWT"| SorWidget
    SorWidget --> |"HTTP (ters vekil)"| FastAPI
    FastAPI --> |"Salt okunur çağrılar (kullanıcı JWT ile)"| REST
    FastAPI <--> Ollama
    RuleEngine --> |"K1 alarmı: /internal/explain"| FastAPI
```

---

## Hızlı Başlangıç

WSL içinde, depo kökünde:

```bash
bash ui/build-ui.sh --install                                  # arayüz paketi
cd faz3 && bash ../faz1/wsl-run.sh setup_dashboard.py && cd .. # panolar ("Kampüs Özeti" ana pano)
make verify                                                    # derleme, birim, parite, ttyt-api testleri
```

Adres: `http://localhost/`. Kullanım rehberi: `http://localhost/ttyt-docs/`. "Sor" ve "Ara" panelleri ana panodadır. Mimari kararlar: [`docs/adr/`](docs/adr/).

---

## Klasör Haritası

| Klasör | İçerik | Ana Sonuç / Kanıt Dosyası |
|---|---|---|
| [`analiz/`](analiz/) | ThingsBoard `v4.4.0.2` kaynak kodu (`13.872` dosya, `277 MB` sığ klon) üzerinde modül boyutu, kural düğümü/widget envanteri, Maven bağımlılığı ve dil çeviri oranı tarama betikleri (`tb-analyze1..3.sh`, `tb-locale.py`, `tb-pomscan.py`) ile ham çıktıları. | [`analiz/analysis1.txt`](analiz/analysis1.txt), [`analiz/analysis2.txt`](analiz/analysis2.txt), [`analiz/analysis3.txt`](analiz/analysis3.txt), [`analiz/locale.txt`](analiz/locale.txt) |
| [`faz0/`](faz0/) | Çekirdek koda dokunmadan `extensions/` üzerinden özel kural düğümü yükleme kanıtı (`91 → 94` `component_descriptor`), `repo.thingsboard.io` erişilemezliğine karşı geliştirilen çevrimdışı `javac --release 25` derleme betikleri ([`faz0/betikler/`](faz0/betikler/)) ve kurulum özeti. | [`faz0/ciktilar/p0-offline-poc-cikti.txt`](faz0/ciktilar/p0-offline-poc-cikti.txt), [`faz0/ciktilar/p0-maven-hata.txt`](faz0/ciktilar/p0-maven-hata.txt), [`faz0/ciktilar/ui-ozel-dugumler-palet-sum.jpg`](faz0/ciktilar/ui-ozel-dugumler-palet-sum.jpg) |
| [`faz1/`](faz1/) | Sabit tohumlu sentetik sıcaklık ve anomali veri üreteci (`generate_data.py`; `4.320` örnek, `16` olay), REST kurulum/yayın/yeniden işleme (`reprocess`) betikleri ve **Kademe 0** (`calculated field` + TBEL z-skoru + donma kuralı) parite ve başarı değerlendirmesi (`evaluate.py`). | [`faz1/results/faz1-sonuclar.md`](faz1/results/faz1-sonuclar.md), [`faz1/results/faz1-sonuclar.json`](faz1/results/faz1-sonuclar.json), [`faz1/results/ui-en-son-telemetri.jpg`](faz1/results/ui-en-son-telemetri.jpg) |
| [`faz2/`](faz2/) | **Kademe 1** mevsimsellik farkındalıklı Java kural düğümü ([`faz2/anomaly-node/`](faz2/anomaly-node/), [`faz2/anomaly-node/README.md`](faz2/anomaly-node/README.md); RLS harmonik/`hat` tabanı + CUSUM + donma, `15` JUnit birim testi), Python referansı (`k1_reference.py`), Java↔Python parite kontrolü ve A/B/C veri setlerinde K0–K1 karşılaştırması. | [`faz2/results/karsilastirma-cevrimdisi.md`](faz2/results/karsilastirma-cevrimdisi.md), [`faz2/results/e2e-platform.md`](faz2/results/e2e-platform.md), [`faz2/results/yanlis-alarm-analizi.md`](faz2/results/yanlis-alarm-analizi.md), [`faz2/results/ui-k1-kural-zinciri.jpg`](faz2/results/ui-k1-kural-zinciri.jpg) |
| [`faz3/`](faz3/) | Çok cihazlı **Akıllı Kampüs** kiti (`Kampüs` → `A Blok`, `B Blok`, `Yurt`, `12` cihaz, `Campus K1 chain`, toplam ve alarm CF'leri), doluluk tabanlı simülatör (`campus_sim.py`; `6.912` mesaj, `13` anomali olayı), `hat` tabanı taraması, 10 tohumlu güven aralığı (`seed_ci.py`), geçmiş toplamların yazımı (`backfill_aggregates.py`), G3 alarm açıklaması sınaması (`g3_alarm_e2e.py`) ve özel SVG widget'ı ([`faz3/widgets/anomaly_timeline.js`](faz3/widgets/anomaly_timeline.js)). | [`faz3/results/seed-ci.md`](faz3/results/seed-ci.md), [`faz3/results/campus-e2e.md`](faz3/results/campus-e2e.md), [`faz3/results/campus-offline-data.md`](faz3/results/campus-offline-data.md), [`faz3/results/campus-offline-data_s2.md`](faz3/results/campus-offline-data_s2.md), [`faz3/results/ui-kampus-panosu.jpg`](faz3/results/ui-kampus-panosu.jpg) |
| [`faz4/`](faz4/) | Çok süreçli MQTT yük üreteci ve WebSocket uçtan uca gecikme ölçüm çerçevesi (`loadtest.py`, [`faz4/README.md`](faz4/README.md); `4` yol × `50` koşu, `~2,25 milyon` ileti), WSL2 saat atlaması analizi, Prometheus → ThingsBoard öz-izleme betiği (`platform_monitor.py`) ve örnek PromQL sorguları ([`faz4/observability/`](faz4/observability/)). | [`faz4/results/yuk-testi-ozet.md`](faz4/results/yuk-testi-ozet.md), [`faz4/results/e1-tablo.md`](faz4/results/e1-tablo.md), [`faz4/results/e1-grafik.png`](faz4/results/e1-grafik.png), [`faz4/results/ui-platform-izleme-ust.jpg`](faz4/results/ui-platform-izleme-ust.jpg) |
| [`faz5/`](faz5/) | Ürünleştirme katmanı: `telegram` bildirim kural düğümü ([`faz5/telegram-node/README.md`](faz5/telegram-node/README.md); `23/23` birim test, sahte sunucuyla `5/5` e2e), `conf/public/` Türkçe yerelleştirme ([`faz5/locale/`](faz5/locale/); `1.050` anahtar, `%87,7 → %95,4`), "Talk to Your Things" marka katmanı ([`faz5/branding/README.md`](faz5/branding/README.md)) ve sistem yöneticisi parola sıfırlama betiği ([`ops/reset-sysadmin-password.sh`](ops/reset-sysadmin-password.sh)). | [`faz5/results/telegram-e2e.md`](faz5/results/telegram-e2e.md), [`faz5/locale/ui-turkce-ana-sayfa.jpg`](faz5/locale/ui-turkce-ana-sayfa.jpg), [`faz5/branding/ui-talk-to-your-things.jpg`](faz5/branding/ui-talk-to-your-things.jpg), [`faz5/locale/merge-ozet.txt`](faz5/locale/merge-ozet.txt) |

| [`ttyt-api/`](ttyt-api/) | Yapay zekâ servisi (FastAPI): "Sor" ([`app/ask.py`](ttyt-api/app/ask.py), anlamsal ve ince araç setleri), "Ara" ([`app/search.py`](ttyt-api/app/search.py), şemayla doğrulanan süzgeç, isteğe bağlı bulanık eşleşme), alarm açıklaması ([`app/explain.py`](ttyt-api/app/explain.py)), haftalık rapor ve AI özeti ([`app/reports.py`](ttyt-api/app/reports.py)); sahte ThingsBoard'la `pytest` testleri ve RQ2/model ölçüm betikleri ([`bench/`](ttyt-api/bench/)). | [`ttyt-api/bench/rq2-sonuclar.md`](ttyt-api/bench/rq2-sonuclar.md), [`ttyt-api/bench/model-deneme/`](ttyt-api/bench/model-deneme/) |
| [`ui/`](ui/) | Arayüz yama seti (marka, giriş sayfası, kullanılmayan özelliklerin kapatılması), derleme betiği ve giriş sonrası ekran denetimi (`check-ui.mjs`). | [`ui/results/`](ui/results/) |
| [`ops/`](ops/) | Servis birimleri (`ttyt-api`, haftalık rapor zamanlayıcısı), nginx ters vekili, Ollama notları, 4.3 geçiş betiği, ortam değişkeni şablonu. | [`ops/README.md`](ops/README.md), [`ops/ollama.md`](ops/ollama.md) |
| [`docs/`](docs/) | Bitirme raporu, mimari karar kayıtları (ADR 0001–0004), 5 dakikalık demo betiği, yerleşik AI kısıtları. | [`docs/bitirme-raporu.md`](docs/bitirme-raporu.md), [`docs/adr/`](docs/adr/), [`docs/demo-5dk.md`](docs/demo-5dk.md) |
---

## Ölçülen Başlıca Sonuçlar Özeti

Tüm sayılar doğrudan deney kayıtlarından ([`NOTLAR.md`](NOTLAR.md)) alınmıştır. **Not:** Aşağıdaki sonuçlar proje 4.3 tabanına geçmeden önce 4.4 üzerinde alınmış "4.4 ölçümü"dür ve kanıt dosyaları olduğu gibi korunur; 4.3'te yeniden koşulan deneyler yeni dosyalara yazılır.

- **Tek Cihaz Anomali Tespiti (Faz 1–2, `4.320` örnek, `16` olay):**
  - *Veri seti A (tasarım):* K0 F1 `0,33` (`14/16` olay, `6,1` yanlış alarm/gün) ↔ **K1 F1 `0,90`** (`16/16` olay, `1,4` yanlış alarm/gün).
  - *Veri seti B (held-out):* K0 F1 `0,32` (`15/16` olay, `5,7` yanlış alarm/gün) ↔ **K1 F1 `0,68`** (`15/16` olay, `2,4` yanlış alarm/gün; ilk günden sonra `0,85`).
  - *Veri seti C (2. harmonik model uyumsuzluğu):* K0 F1 `0,27` ↔ K1 (`1` harmonik) F1 `0,41` ↔ **K1 (`2` harmonik) F1 `0,92`**.
- **Akıllı Kampüs Çok Cihazlı Senaryo (Faz 3, `12` cihaz, `6.912` mesaj, `13` olay):**
  - *S1 (geliştirme):* K0 F1 `0,04` (`10/13` olay, `85` yanlış alarm) ↔ **K1 (`hat` tabanı, `24` düğüm) F1 `0,44`** (`13/13` olay, `16` yanlış alarm).
  - *S2 (held-out):* K0 F1 `0,13` (`11/13` olay, `77` yanlış alarm) ↔ **K1 (`hat` tabanı) F1 `0,77`** (`13/13` olay, `16` yanlış alarm).
  - *10 tohum (10 Aralık 2026, 4.3):* K0 F1 `0,11` (%95 GA `[0,10; 0,13]`) ↔ **K1 F1 `0,55`** (`[0,43; 0,66]`, aralık `0,40–0,82`; duyarlılık `0,87`, kesinlik `0,42`). S2'deki `0,77` iyimser bir çekiliştir; K1 her tohumda K0'dan yüksektir ([`faz3/results/seed-ci.md`](faz3/results/seed-ci.md)).
- **Doğal Dil Sorgu (RQ2, sahte kampüs, her sayı tek koşu):**
  - *Araç seti:* anlamsal araçlar `44/48` ↔ ince REST sarmalayıcı `4/48` (`qwen2.5:7b`, işlemci); ince setin doğruları neredeyse yalnız yazma reddi.
  - *Varsayılan model `gemma4:12b` (ekran kartı):* 101 soruda `101` doğru (`qwen2.5:7b` `95`, `qwen3:8b` `98`), ortanca `3,3 sn`; ek 26 zor soruda `26/26`. "Ara": 15 cümlede `14` birebir süzgeç, `15/15` doğru sonuç, ortanca `1,8 sn`.
  - *AI alarm açıklaması:* kampüs zincirinde K1 alarmından AI açıklamalı Telegram iletisine `10,1 sn`; açıklama gerçek K1 verisiyle (z-skor, kural, taban çizgisi) yazılır, veride olmayan sayı içerirse atılır.
- **Yük ve Uçtan Uca Gecikme (Faz 4, `20` cihaz ana merdiven, MQTT QoS 1 → WebSocket):**
  - *Yalnızca kaydet (`min`):* `12.800 ileti/sn`'ye kadar `%100` kayıt; `50/sn`'de `74 ms`, `12.800/sn`'de `148 ms` ortanca gecikme (`0,19 ms` CPU/ileti).
  - *K1 Java düğümü (`k1`):* `6.400 ileti/sn` eksiksiz ve ölçülü (`12.800/sn`'de `%100` kayıt); `50/sn`'de `86 ms`, `6.400/sn`'de `264 ms` ortanca gecikme (`0,33 ms` CPU/ileti).
  - *K0 Calculated Field (`cf`):* `200 ileti/sn` sınır (`%99,9` tamlık, `691 ms` ortanca gecikme; `400/sn`'de `%87,6` tamlık). Kuyruk yoklama aralığını `1000 ms → 100 ms` indirmek `50–200/sn` ortanca gecikmesini `~0,65 sn → ~0,23 sn` düzeyine çekerken verim sınırını değiştirmemiştir.

---

## Temel Proje Belgeleri

- **[`docs/bitirme-raporu.md`](docs/bitirme-raporu.md):** Bitirme raporu: problem, araştırma soruları, mimari, yöntem, bulgular, sınırlar.
- **[`NOTLAR.md`](NOTLAR.md):** Kurulumdan bugüne tüm mühendislik kararları, karşılaşılan sorunlar, deney tabloları, açık sınırlamalar, dosya/konum envanteri ve sunum notları.
- **[`LICENSE`](LICENSE) ve [`NOTICE`](NOTICE):** Kendi kodumuzun Apache 2.0 lisansı ve ThingsBoard CE 4.3 atfı.
- **[`PLAN-AI-PANEL.md`](PLAN-AI-PANEL.md):** Capstone araştırma soruları (**RQ1** ve **RQ2**), doğal dilde sorgu paneli mimarisi ("Sor" widget'ı, FastAPI JWT iletimi, anlamsal ve ince araç setleri, `~48` soruluk benchmark) ve 6 haftalık uygulama planı.

---

## Lisans ve Atıf

- **Kendi kodumuz — Apache License 2.0:** Bu depodaki bize ait kod ve belgeler (kural düğümleri, kurulum/ölçüm betikleri, `ttyt-api`, belgeler) [`LICENSE`](LICENSE) dosyasındaki Apache License 2.0 koşullarıyla sunulur. Java paket öneki: `com.ttyt`.
- **Taban — ThingsBoard CE 4.3 (Apache 2.0):** Ürün, ThingsBoard Community Edition `4.3.1.9` (Apache License 2.0, *Copyright The Thingsboard Authors*, <https://github.com/thingsboard/thingsboard>) tabanı üzerine kuruludur. Çekirdek paket resmi `.deb` sürümüyle, değiştirilmeden kurulur. Atıf metni [`NOTICE`](NOTICE) dosyasındadır.
- **Değiştirilen dosyalar:** ThingsBoard kaynağından türeyen ve yamalanan dosyalar özgün telif başlığını korur ve "Talk to Your Things için değiştirildi" notunu taşır.
- **Ad ve logo:** ThingsBoard adı ve logosu bu ürünü tanıtmak için kullanılmaz; ürün adı **Talk to Your Things**'tir.
- **Lisans anahtarı gerekmez:** 4.3 CE tabanında lisans anahtarı, süre sınırı ya da geliştirme modu filigranı yoktur.
- **Neden 4.3?** ThingsBoard 4.4 ve sonrası Apache 2.0 dışında, kaynağı açık bir lisansla sunulduğundan proje 4.3 sürümüne taşınmıştır. 4.4 kaynak kodundan hiçbir şey kopyalanmamıştır; 4.3 güvenlik güncellemeleri 20 Temmuz 2027'ye kadar sürmektedir. Geçiş adımları [`ops/README.md`](ops/README.md) dosyasındadır.

*(Bu özet bilgilendirme amaçlıdır, hukuki tavsiye niteliği taşımaz.)*
