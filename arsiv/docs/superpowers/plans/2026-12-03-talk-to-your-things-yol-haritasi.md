# Talk to Your Things: taban platform'dan Ayrılma ve Özellik Yol Haritası

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Hedef:** Projeyi taban platform 4.4 (BUSL 1.1) yerine Apache 2.0 lisanslı taban platform 4.3 tabanına taşımak. Ardından ürünü tamamen "Talk to Your Things" adıyla sunmak. Lisans anahtarı ve 4.4'e özgü lisans yerlerini kaldırmak. Kullanılmayan özellikleri kapatıp yerine kendi özelliklerimizi koymak. Eksik özellikleri (PE ve 4.4'te olup 4.3 CE'de olmayanlar) belirleyip seçilenleri kendi kodumuzla yazmak. Yerel yapay zekâ (Ollama) için yer açıp AI sorgu, AI arama, AI alarm açıklaması ve AI rapor özetini eklemek.

**Mimari:** Arka uç, resmi 4.3 `.deb` paketiyle kurulur ve çekirdek jar'a dokunulmaz. Özelleştirme dört katmanda yapılır:
- `extensions/`: kendi kural düğümlerimiz.
- `conf/public/`: 4.3 kaynağından yamalarla derlenen kendi arayüz paketimiz.
- `thingsboard.conf`: kullanılmayan özellikleri kapatan ortam değişkenleri.
- Ayrı bir FastAPI servisi (`ttyt-api`): yapay zekâ ve rapor özellikleri. Bir ters vekil arkasında aynı adresten sunulur.

**Teknoloji:** taban platform `v4.3.1.9` (ya da güncel 4.3.x yaması), PostgreSQL, OpenJDK 17, Angular (`ui-ngx` 4.3), Python 3 + FastAPI, Ollama, nginx, WSL2 Ubuntu.

**Kaynak belgeler:** [`README.md`](../../../README.md), [`NOTLAR.md`](../../../NOTLAR.md), [`PLAN-AI-PANEL.md`](../../../PLAN-AI-PANEL.md), [`docs/adr/0001-cevrimdisi-derleme.md`](../../adr/0001-cevrimdisi-derleme.md).

Bu belge bir **yol haritası**. Faz A–H bağımsız alt sistemler. Her fazdan önce o faza ait ayrıntılı, testli görev planı (`docs/superpowers/plans/` altında ayrı dosya) yazılacak. Buradaki görevler kapsamı, kararları ve "bitti" ölçütünü sabitliyor.

## Global Kısıtlar

- **Taban:** taban platform `4.3.x`, Apache 2.0. 4.3 güvenlik güncellemeleri **20 Temmuz 2027**'ye kadar sürüyor (taban platform'un "One taban platform" duyurusu).
- **4.4 kodu kopyalanmaz.** 4.4 BUSL 1.1 lisanslı. 4.4'te gördüğümüz bir özelliği istiyorsak sıfırdan kendimiz yazarız.
- **Ürün adı:** `Talk to Your Things`. Kod adı: `ttyt`. Java paket öneki: `com.ttyt` (kullanıcı değiştirebilir, tek yerden). 
- **İç adlar korunur:** `thingsboard` systemd servisi, `/usr/share/thingsboard`, `/etc/thingsboard` ve veritabanı tablo adları değişmez. Kullanıcıya görünmüyorlar; değiştirmek paketi yeniden üretmeyi gerektirir.
- **Apache 2.0 yükümlülükleri:**
  - taban platform'un `LICENSE` ve `NOTICE` dosyaları korunur.
  - Yamalanan kaynak dosyalarda telif başlığı kalır ve "Talk to Your Things için değiştirildi" notu eklenir.
  - taban platform adı ve logosu ürünü tanıtmak için kullanılmaz.
- **Akademik dürüstlük:** Arayüz yalnızca "Talk to Your Things" der. README, bitirme raporu ve "Hakkında" metni ise ürünün taban platform 4.3 (Apache 2.0) üzerine kurulduğunu açıkça yazar.
- **Kanıt dosyalarına dokunulmaz:** `*/results/`, `*/ciktilar/` ve ekran görüntüleri değiştirilmez. 4.4 üzerinde alınmış sonuçlar "4.4 ölçümü" olarak kalır. 4.3'te yeniden koşulan deneyler yeni dosyalara yazılır.
- **Klasör düzeni:** `faz0..faz5` yerinde kalır. Yeni klasörler: `ui/`, `ttyt-api/`, `ops/`.
- **Belgeler:** Türkçe.
- **Güvenlik:**
  - Ollama ve `ttyt-api` yalnızca `127.0.0.1` adresini dinler.
  - Yapay zekâ araçları salt okunurdur ve kullanıcının JWT'siyle çağrılır.
  - Cihaz adları, öznitelikler ve alarm metinleri modele güvenilmeyen veri olarak verilir.

## Önce Doğrulanacaklar (Faz A başında)

1. `v4.3.1.9` etiketindeki `LICENSE` dosyası Apache 2.0 mı? `NOTICE` dosyası var mı, içinde ne yazıyor?
2. 4.3'ün çalışma zamanı Java 17 mi? (`.deb` bağımlılıkları ve kurulum belgesi.)
3. 4.3'te `AI models` ayarı ve `AI request` kural düğümü var mı, Ollama sağlayıcısı listede mi? (Belgeler CE'de olduğunu söylüyor, sürüm belirtmiyor.)
4. Projedeki calculated field ve alarm kuralı JSON'ları 4.3 şemasına uyuyor mu? (`faz1/setup_platform.py`, `faz3/setup_campus.py`, `faz4/setup_monitor.py`.)
5. `ui-ngx` 4.3, `repo.thingsboard.io` olmadan yalnızca npm kayıt deposuyla derlenebiliyor mu?

## Review Focus

- **Yeniden adlandırılan düğümler paletten kaybolabilir.** taban platform yalnızca `PLUGINS_SCAN_PACKAGES` içindeki paketleri tarar. Varsayılan değer `org.thingsboard.server.extensions,org.thingsboard.rule.engine` (kurulu `thingsboard.yml`, satır 158). `com.ttyt` eklenmezse düğümler yüklenmez. A3/B1'deki doğrulama, `component_descriptor` sayısını ve iki düğüm adını kontrol eder.
- **4.4 veritabanı 4.3'e taşınamaz.** Sürüm düşürme göçü yok. Eski veritabanı `pg_dump` ile yedeklenir. 4.3'te sıfır veritabanı kurulur ve `provision.py` ile her şey yeniden yaratılır. A1'de yedeğin geri yüklenebildiği sınanır.
- **Arayüz derlemesi başarısız olabilir.** C1'de fallback olarak mevcut yöntem kalır: `conf/public` katmanı ve derlenmiş `chunk` dosyasına `sed` yaması.
- **Prompt injection (zararlı talimat) ve dışarı açık Ollama.** Ollama'nın kimlik doğrulaması yok. F1, Ollama'nın yalnızca `127.0.0.1`'i dinlediğini sınar. G1/G2 testlerinde adı zararlı talimat içeren 3 cihaz bulunur.
- **LLM'nin uydurduğu filtre alanları.** AI arama, model çıktısını bir JSON şemasıyla ve izinli alan listesiyle doğrular. Şemaya uymayan sorgu taban platform'a gönderilmez. G2'de bunun için test var.

---

## Faz A: 4.3 tabanına geçiş

### Görev A1: Yedek ve 4.3 kurulumu

**Dosyalar:**
- Oluştur: `ops/migrate-to-43.sh`, `ops/README.md`
- Değiştir: `/etc/thingsboard/conf/thingsboard.conf` (betik içinden, önce yedeklenir)

- [ ] 4.4'ü yedekle: `pg_dump` (veritabanı), `/etc/thingsboard/conf`, `/usr/share/thingsboard/conf/public`, `/usr/share/thingsboard/extensions`. Hepsi `/opt/ttyt-yedek/4.4/` altına gider. Sonra yedeği boş bir veritabanına geri yükleyip tablo sayısını karşılaştır.
- [ ] İki dosya indir: `thingsboard-4.3.1.9.deb` (GitHub releases) ve `v4.3.1.9` etiketinin sığ klonu (`/opt/tbsrc/thingsboard-4.3`). **İndirmeden önce kullanıcıya dosya adı, kaynak ve boyut sorulur.** Ardından "Önce Doğrulanacaklar" 1–3 kontrol edilir.
- [ ] OpenJDK 17'yi kur. 4.4 paketini kaldır, 4.3 `.deb` paketini kur, sıfır veritabanıyla `install.sh` çalıştır.
- [ ] `thingsboard.conf` dosyasından `NON_PRODUCTION_USE` ve `TB_LICENSE_SECRET` satırlarını sil. Faz 4'te eklenen Prometheus ayarlarını `/opt/tbsrc/thingsboard.conf.faz4-oncesi` farkından yeniden uygula.
- [ ] **Doğrulama:** `curl -s -o /dev/null -w '%{http_code}' http://localhost:8080/login` komutu `200` döner. Günlükte lisans ya da "Development mode" satırı yoktur.

### Görev A2: Düğümleri Java 17 ile derleme

**Dosyalar:** Değiştir: `build.sh`, `faz2/anomaly-node/build-offline.sh`, `faz5/telegram-node/build-offline.sh`, `docs/adr/0001-cevrimdisi-derleme.md` (4.3 notu)

- [ ] `--release 25` olan yerleri `--release 17` yap. `TB_FAT_JAR` aynı yolda kalır, çünkü 4.3 paketi de `/usr/share/thingsboard/bin/thingsboard.jar` yolunu kullanır.
- [ ] **Doğrulama:** `bash build.sh` → anomaly-node `11/11` test, telegram-node `14/14` test, iki jar üretilir.

### Görev A3: Kurulum ve 4.3 uyumu

**Dosyalar:** Değiştir (gerekirse): `faz1/setup_platform.py`, `faz3/setup_campus.py`, `faz4/setup_monitor.py`

- [ ] Jar'ları `extensions/` klasörüne kopyala ve `python3 provision.py` çalıştır. 4.3 şemasına uymayan CF ya da alarm kuralı JSON'larını düzelt.
- [ ] **Doğrulama:** `provision.py` 6/6 adımı hatasız bitirir. Kural düğümü paletinde `anomaly` ve `telegram` düğümleri görünür.

### Görev A4: 4.3'te yeniden ölçüm

**Dosyalar:** Oluştur: `faz1/results/faz1-sonuclar-43.md`, `faz2/results/e2e-platform-43.md`, `faz3/results/campus-e2e-43.md`, `faz4/results/yuk-testi-ozet-43.md`, `faz5/results/telegram-e2e-43.md`

- [ ] Şu sınamaları 4.3'te tekrar koş: Faz 1 parite, Faz 2 e2e, Faz 3 kampüs e2e (S2), telegram e2e (5/5). Faz 4 için 4 yolda 50 koşu yerine her yolda tek merdiven koşulur (kullanıcı tam tekrarı isterse 50 koşu).
- [ ] **Doğrulama:**
  - Parite farkları 4.4'teki eşiklerin altında kalır: `|Δz| ≤ 1e-11`, bayrak farkı `0`.
  - F1 değerleri 4.4 değerleriyle bir tabloda yan yana yazılır.

---

## Faz B: Yeniden adlandırma ve lisans temizliği

### Görev B1: Java paketleri

**Dosyalar:**
- Taşı: `faz2/anomaly-node/src/{main,test}/java/org/thingsboard/rule/engine/node/analytics/*` → `.../com/ttyt/rule/analytics/`
- Taşı: `faz5/telegram-node/src/{main,test}/java/org/thingsboard/rule/engine/node/notification/*` → `.../com/ttyt/rule/notification/`
- Değiştir: `build.sh`, iki `build-offline.sh`, `faz2/setup_k1_platform.py`, `faz3/setup_campus.py`, `faz3/campus_parity.py`, `faz5/telegram_e2e.py`, `thingsboard.conf`

- [ ] Paket adlarını değiştir. `Tb` önekini sınıf adlarından kaldır: `TbAnomalyDetectionNode` → `AnomalyDetectionNode`, `TbTelegramNode` → `TelegramNode`.
- [ ] Kurulum betiklerindeki düğüm `type` dizgilerini yeni sınıf adına çevir.
- [ ] `thingsboard.conf` dosyasına şunu ekle: `export PLUGINS_SCAN_PACKAGES=org.thingsboard.server.extensions,org.thingsboard.rule.engine,com.ttyt`.
- [ ] `faz0/` klasörüne dokunma: içindeki PoC dosyaları tarihsel kanıt.
- [ ] **Doğrulama:**
  - `bash build.sh` testleri geçer.
  - Yeniden başlatmadan sonra `component_descriptor` tablosunda `com.ttyt.rule.analytics.AnomalyDetectionNode` ve `com.ttyt.rule.notification.TelegramNode` vardır.
  - `grep -rn "org.thingsboard.rule.engine.node" --include=*.java --include=*.py --include=*.sh` komutu `faz0/` dışında sonuç vermez.

### Görev B2: Lisans yerleri ve proje kimliği

**Dosyalar:**
- Sil: `faz5/license/activate-license.sh`
- Taşı: `faz5/license/reset-sysadmin-password.sh` → `ops/`. `sysadmin.local` `.gitignore` içinde kalır ve depoya girmez.
- Oluştur: `LICENSE` (kendi kodumuz; lisans türünü kullanıcı seçer, öneri Apache 2.0), `NOTICE` (taban platform 4.3 atfı ve onun `NOTICE` metni)
- Değiştir: `README.md` (başlık, özet, mimari şema, "Lisans ve Atıf" bölümü baştan yazılır), `faz5/branding/README.md`, `PLAN-AI-PANEL.md` (bölüm 6 ve lisans anahtarı adımı kaldırılır), `NOTLAR.md` (sonuna "4.3'e geçiş" bölümü eklenir, geçmiş kayıtlar silinmez)

- [ ] README'den BUSL, `NON_PRODUCTION_USE`, "Powered by taban platform künyesi korunmak zorunda" ve 30 gün sınırı anlatımını çıkar. Yerine Apache 2.0 atfını yaz.
- [ ] **Doğrulama:** `grep -rniE "BUSL|NON_PRODUCTION|TB_LICENSE|license\.thingsboard" --exclude-dir=.git --exclude-dir=results --exclude-dir=ciktilar .` komutu yalnızca `NOTLAR.md` dosyasının tarihsel bölümlerinde sonuç verir.

---

## Faz C: Arayüz markası ve kullanılmayan özellikleri kapatma

### Görev C1: Kendi arayüz paketimiz (yama seti)

**Dosyalar:**
- Oluştur: `ui/build-ui.sh`, `ui/patches/*.patch`, `ui/README.md`, `ui/assets/` (logolar `faz5/branding/*.svg` klasöründen taşınır)
- Değiştir: `faz5/branding/install-branding.sh` (yerine `ui/build-ui.sh --install` gelir; eski betik C1 başarısız olursa fallback olarak kalır)

Arayüzün 384 bin satırlık kaynağı depoya konmaz. `build-ui.sh` şu adımları yapar:
1. `/opt/tbsrc/thingsboard-4.3/ui-ngx` klasörünü geçici bir kopyaya alır.
2. `ui/patches/` altındaki yamaları uygular.
3. `npm`/`yarn` ile üretim derlemesi yapar.
4. Çıktıyı `/usr/share/thingsboard/conf/public/` klasörüne yazar.

Yamaların kapsamı:
- [ ] Ad: `appTitle` ve `platformName` → `Talk to Your Things`. Sekme başlığı, giriş sayfası, kenar çubuğu ve "Powered by" künyesi kendi markamızı gösterir.
- [ ] Logolar ve favicon kendi çizimimizle değiştirilir.
- [ ] Yardım bağlantıları `thingsboard.io/docs` yerine kendi belge sayfamıza (`/ttyt-docs/`, `ui/docs/` klasöründen statik) yönlendirilir ya da gizlenir.
- [ ] Çevirideki "taban platform" geçen 36 Türkçe dizge `Talk to Your Things` olur. Faz 5'teki `merge_tr.py`, 4.3 anahtarlarıyla yeniden çalıştırılır.
- [ ] "Hakkında" iletişim kutusuna "taban platform 4.3 (Apache 2.0) tabanlıdır" atfı ve `NOTICE` metni eklenir.
- [ ] C2'de kapatılan özelliklerin menü öğeleri gizlenir.
- [ ] **Doğrulama:**
  - Tarayıcıda giriş sayfası, ana sayfa, kural zinciri ve pano sayfalarında `document.body.innerText` içinde "taban platform" geçmez (Hakkında hariç).
  - Her sayfanın ekran görüntüsü `ui/results/` klasörüne kaydedilir.

### Görev C2: Kullanım envanteri ve kapatma

**Dosyalar:**
- Oluştur: `analiz/kullanim_envanteri.py`, `analiz/kullanim-envanteri.md`
- Değiştir: `thingsboard.conf`

- [ ] Betik, çalışan sistemden REST ile şunları sayar:
  - Kural zincirlerindeki düğüm türleri.
  - Panolardaki widget paketleri.
  - CF türleri.
  - Alarm kuralı sayısı.
  - Kullanılan aktarım protokolleri (cihaz profillerinden).
- [ ] Notlardan çıkan ön envanter aşağıda. Betik bunu doğrular.

| Durum | Özellik |
|---|---|
| **Kullanılıyor** | HTTP ve MQTT aktarımı, WebSocket abonelikleri, kural motoru ve kendi düğümlerimiz, calculated fields (betik, toplam, alarm), varlık hiyerarşisi ve ilişkiler, panolar ve özel widget, REST API, `/actuator/prometheus` |
| **Kullanılmıyor, kapatılacak** | CoAP (`COAP_ENABLED=false`), LwM2M (`LWM2M_ENABLED=false`), SNMP (`SNMP_ENABLED=false`), Edge (`EDGES_ENABLED=false`) |
| **Kullanılmıyor, menüden gizlenecek** | OTA güncellemeleri, sürüm kontrolü (git), mobil uygulama merkezi, ağ geçitleri; envanter doğrularsa geofencing ve propagation CF türleri |
| **Şimdilik kullanılmıyor, açık kalacak** | `AI models` ve `AI request` düğümü (G3'te kullanılabilir), bildirim merkezi |

- [ ] **Doğrulama:**
  - Yeniden başlatmadan sonra `ss -lntu` çıktısında CoAP (`5683`), LwM2M (`5685`) ve SNMP (`1620`) portları dinlenmez.
  - `provision.py` ve A4 sınamaları yine geçer.

---

## Faz D: Kullanılmayan özellikler yerine kendi özelliklerimiz

| taban platform'daki | Karar | Yerine gelen (kendi kodumuz) |
|---|---|---|
| Varsayılan ana sayfa (belge bağlantıları, hızlı başlangıç kartları) | Değiştir | Kendi **"Kampüs Özeti"** ana panomuz. CE'deki "ana pano" ayarıyla kiracıya ve müşteriye atanır. |
| thingsboard.io yardım bağlantıları | Değiştir | `ui/docs/` altında kısa Türkçe kullanım belgesi (C1). |
| Bildirim kanalları (Slack, Teams, SMS) | Kullanılmıyor | **Telegram düğümü** (zaten yazıldı, Faz 5). |
| Çözüm şablonları (PE) | Eksik | `provision.py` ile **kampüs şablonu**. Bina ve cihaz sayısı parametreyle verilir. |

### Görev D1: Kampüs Özeti ana panosu
**Dosyalar:** Oluştur: `faz3/dashboards/kampus-ozet.json`. Değiştir: `faz3/setup_dashboard.py`
- [ ] Panoda olacaklar: bina başına son değerler, açık alarm sayısı, son 24 saatteki K1 anomalileri (`anomaly_timeline` widget'ı) ve "Sor" widget'ı için ayrılmış alan (G1 gelene kadar "yakında" kartı).
- [ ] **Doğrulama:** Kiracı yöneticisi giriş yapınca ilk bu panoyu görür.

### Görev D2: Kampüs şablonu parametreleri
**Dosyalar:** Değiştir: `provision.py`, `faz3/setup_campus.py`
- [ ] Yeni parametreler: `--buildings N` ve `--devices-per-building M`. Varsayılan değerler bugünkü 3 bina ve 12 cihazı aynen üretir.
- [ ] **Doğrulama:** `python3 provision.py --dry-run --only campus --buildings 4` dökümünde 4 bina görünür. Varsayılan çalıştırma bugünküyle aynı varlıkları üretir.

---

## Faz E: Eksik özellik analizi

4.3 CE'de olmayan özellikler iki kaynaktan geliyor: PE'de olanlar (taban platform'un CE ve PE karşılaştırma sayfası) ve 4.4 ile gelenler. Hiçbir maddede 4.4 ya da PE kodu kopyalanmaz.

| Eksik özellik | Kaynak | Karar | Gerekçe ve kapsam |
|---|---|---|---|
| White-labeling | PE | **Yapılır** | C1 yama seti. |
| Raporlama ve zamanlama | PE | **Yapılır** (E1) | Haftalık kampüs raporu Telegram'a ve e-postaya gider. G4 bu rapora AI özeti ekler. |
| Gizli bilgi deposu (secrets storage) | PE | **Küçük sürüm** (E2) | Telegram bot token'ı ve LLM anahtarları kural zinciri JSON'unda değil, `ttyt-api` ortam dosyasında durur (izin `600`). |
| AI Solution Creator ve AI Assistant | PE/Cloud | **Kendi sürümümüz** | G1 "Sor" paneli ve G2 AI arama. |
| Çözüm şablonları | PE | **Kendi sürümümüz** | D2. |
| Ayrıntılı rol tabanlı yetki (RBAC) | PE | Yapılmaz | Kiracı ve müşteri ayrımı kampüse yetiyor. AI araçları kullanıcının JWT'siyle çalıştığı için yetkiler zaten korunur. |
| SSO ve OAuth2 | PE | Yapılmaz | Tek kurum, yerel kullanıcılar yeterli. |
| Platform entegrasyonları (AWS IoT, Azure, Kafka, LoRaWAN, Sigfox) ve 400+ payload kod çözücü | PE | Yapılmaz | Kampüs cihazları MQTT ve HTTP kullanıyor. CE'de Kafka, RabbitMQ, AWS ve GCP kural düğümleri zaten var. |
| Remote Agents | 4.4 | Yapılmaz | Tek sunucu. |
| Yeni ana sayfa tasarımı | 4.4 | Kısmen | D1 ana panosu. 4.4 arayüz kodu kopyalanmaz. |
| Kural zinciri notları | 4.4 | Yapılmaz | Düğüm açıklama alanı yetiyor. |
| Citus ile PostgreSQL ölçekleme | 4.4 | Yapılmaz | Tek sunucu, yük testi sınırları belli. |

### Görev E1: Zamanlanmış kampüs raporu
**Dosyalar:** Oluştur: `ttyt-api/app/reports.py`, `ttyt-api/tests/test_reports.py`, `ops/ttyt-report.timer`, `ops/ttyt-report.service`
- [ ] Fonksiyon: `build_weekly_report(client, start: datetime, end: datetime) -> Report`. Rapor şunları içerir: bina başına ortalama, en düşük ve en yüksek sıcaklık; alarm sayısı; K1 anomali olayları; en çok alarm üreten 5 cihaz. Çıktı HTML ve düz metin.
- [ ] Zamanlama yeni bir kütüphane kullanmaz: haftada bir `systemd` timer `python -m app.reports --send` komutunu çalıştırır.
- [ ] **Test:** Sabit kampüs verisinde (`faz3/data_s2`) bina ortalamaları ve alarm sayıları Python ile hesaplanmış beklenen değerlere eşit.
- [ ] **Doğrulama:** `pytest ttyt-api/tests/test_reports.py` geçer. Sahte Telegram sunucusuna tek mesaj gider.

### Görev E2: Gizli bilgiler
**Dosyalar:** Oluştur: `ttyt-api/.env.example`. Değiştir: `faz5/telegram-node` (token'ı yapılandırmada değil ortam değişkeninde de arayabilsin), `faz5/telegram_e2e.py`
- [ ] Token'ın bulunma sırası: önce düğüm yapılandırmasındaki `botToken`, boşsa `TTYT_TELEGRAM_BOT_TOKEN` ortam değişkeni.
- [ ] **Test:** Yapılandırmadaki token boş ve ortam değişkeni dolu olduğunda istek ortam değişkenindeki token'la gider.
- [ ] Mevcut 14 test geçmeye devam eder.

---

## Faz F: Yerel yapay zekâ altyapısı

### Görev F1: Ollama kurulumu ve model seçimi
**Dosyalar:** Oluştur: `ops/ollama.md`, `ttyt-api/bench/model_secimi.py`, `ttyt-api/bench/model-secimi.md`
- [ ] Ollama'yı kur (WSL ya da Windows; bellek ölçümüne göre karar verilir). Yalnızca `127.0.0.1:11434` dinlenir.
- [ ] WSL bellek sınırını `.wslconfig` ile taban platform, PostgreSQL ve model aynı anda sığacak şekilde ayarla.
- [ ] Araç çağırma (tool calling) destekleyen ve Türkçesi iyi 2–3 küçük model dene. Her biri için 10 soruluk mini sette araç seçim doğruluğunu, p50 gecikmeyi ve bellek tüketimini ölç.
- [ ] **Doğrulama:**
  - Windows tarafındaki ağ adresinden `11434` portuna bağlantı reddedilir.
  - Seçilen model mini sette araç seçiminde `≥ 8/10` alır.

### Görev F2: `ttyt-api` iskeleti ve ters vekil
**Dosyalar:** Oluştur: `ttyt-api/app/main.py`, `ttyt-api/app/llm.py`, `ttyt-api/app/ttyt_client.py`, `ttyt-api/requirements.txt`, `ttyt-api/tests/test_health.py`, `ops/nginx-ttyt.conf`, `ops/ttyt-api.service`
- [ ] `llm.py`: `chat(messages, tools) -> LlmReply`. `LLM_PROVIDER=ollama|anthropic` değişkeniyle seçilir. Ollama, OpenAI uyumlu `/v1` uç noktası üzerinden kullanılır. Bulut modeli varsayılan olarak `claude-sonnet-5-5` olur, RQ2 karşılaştırması için.
- [ ] `ttyt_client.py`: Kullanıcının `X-Authorization` başlığındaki JWT'yi olduğu gibi taban platform'a iletir. JWT hiçbir zaman modele verilmez.
- [ ] nginx: `/` taban platform'a (`8080`), `/ai/` ise `ttyt-api`'ye (`8000`) yönlenir. Widget aynı adresten çağırdığı için CORS gerekmez.
- [ ] **Test:**
  - `GET /ai/health` → `200`, yanıtta `{"llm": "ollama", "tb": "ok"}`.
  - JWT olmadan gelen `/ai/ask` isteği → `401`.

---

## Faz G: Yapay zekâ özellikleri

`PLAN-AI-PANEL.md` bölüm 2–3'teki mimari ve test seti aynen geçerli. Bu faz o planı uygular ve AI aramayı ekler.

### Görev G1: "Sor" doğal dil sorgu paneli
**Dosyalar:** Oluştur: `ttyt-api/app/tools/semantic.py` (`resolve_scope_devices`, `rank_alarms`, `aggregate_telemetry`, `explain_anomaly_alarms`, `compare_entities`, `get_timeseries`), `ttyt-api/app/tools/thin.py` (`list_entities`, `list_relations`, `list_alarms`, `get_timeseries`), `ttyt-api/app/ask.py`, `faz3/widgets/sor_widget.js`, `ttyt-api/tests/test_ask.py`
- [ ] Endpoint: `POST /ai/ask {question, toolset: "semantic"|"thin"}`. Yanıt: `{answer, tool_calls, chart}`.
- [ ] "Dün" gibi zaman ifadeleri `Europe/Istanbul` saat dilimine göre çözülür.
- [ ] `get_timeseries` en fazla 60 nokta döner ya da `agg` parametresi zorunludur.
- [ ] Widget saf DOM/SVG ile yazılır, `anomaly_timeline.js` yöntemiyle. D1 panosundaki ayrılmış alana yerleşir.
- [ ] **Test:**
  - "Dün A Blok'ta en yüksek sıcaklık hangi cihazdaydı?" sorusunda sahte LLM ile araç zinciri doğru çalışır ve cevap beklenen cihaz adını içerir.
  - Adı zararlı talimat içeren cihaz, araç çağrısı ya da yazma isteği tetiklemez.

### Görev G2: AI arama
**Dosyalar:** Oluştur: `ttyt-api/app/search.py`, `ttyt-api/app/search_schema.json`, `faz3/widgets/ara_widget.js`, `ttyt-api/tests/test_search.py`
- [ ] Endpoint: `POST /ai/search {query}`. Yanıt: `[{entity_type, id, name, why, link}]`.
- [ ] Akış:
  1. LLM, sorguyu taban platform Entity Data Query filtresine çevirir. İzinli alanlar: varlık türü, profil, ad, üst varlık ilişkisi, öznitelik ve telemetri anahtarı karşılaştırması, alarm durumu.
  2. Filtre `search_schema.json` ile doğrulanır.
  3. Geçerli filtre `POST /api/entitiesQuery/find` ve gerekirse ilişki sorgusuyla çalıştırılır.
- [ ] İsteğe bağlı bulanık eşleşme: Ollama gömme (embedding) modeliyle varlık adı ve açıklamalarından bellekte küçük bir dizin kurulur, yazım hatalı ya da eş anlamlı aramalar karşılanır. İlk sürümde kapalıdır, bayrakla açılır.
- [ ] **Test:**
  - "B Blok'ta son 1 saatte alarmı olan sıcaklık sensörleri" sorgusu beklenen filtre JSON'una dönüşür.
  - Şemada olmayan bir alan üreten sahte LLM çıktısı taban platform'a gönderilmez ve `422` döner.
  - Kullanıcının göremediği müşteri cihazları sonuçta çıkmaz (JWT kapsamı).

### Görev G3: AI alarm açıklaması
**Dosyalar:** Değiştir: `faz3/setup_campus.py` (kampüs zincirine dal eklenir). Oluştur: `ttyt-api/app/explain.py`, `ttyt-api/tests/test_explain.py`
- [ ] K1 alarmı oluşunca alarm ayrıntıları (`k1_zscore`, kural, taban çizgisi) ve son 2 saatin özeti LLM'ye gider. 3 cümlelik Türkçe açıklama alarm yorumu olarak yazılır (`POST /api/alarm/{id}/comment`) ve Telegram mesajına eklenir.
- [ ] Kod yazmadan önce 4.3'teki `AI request` düğümü + Ollama denenir. Yeterliyse `explain.py` yazılmaz. Yetmezse "REST API call" düğümüyle `ttyt-api` çağrılır.
- [ ] **Test:** Sabit bir alarm girdisiyle üretilen istem cihaz metnini güvenilmeyen veri olarak işaretler. LLM yanıt vermezse alarm yine oluşur ve Telegram açıklamasız gider.

### Görev G4: AI rapor özeti
**Dosyalar:** Değiştir: `ttyt-api/app/reports.py`, `ttyt-api/tests/test_reports.py`
- [ ] E1 raporunun başına LLM'nin yazdığı 1 paragraflık özet eklenir. Özet yalnızca rapordaki sayıları kullanabilir.
- [ ] **Test:** Özette rapor tablosunda olmayan bir sayı geçerse özet atılır ve rapor özetsiz gönderilir.

---

## Faz H: Deneyler, rapor, demo

`PLAN-AI-PANEL.md` bölüm 4'teki 4–6. haftalar aynen uygulanır:
- RQ2 deneyleri: 2 araç seti × bulut ve yerel model, ~48 soruluk test seti; AI arama için ek 15 soru.
- Özellik dondurma.
- `NOTLAR.md` bitirme raporuna dönüştürülür. Mimari karar kayıtları (ADR) eklenir: 0002 "4.3 tabanına geçiş", 0003 "arayüz yama seti", 0004 "yerel LLM ve ters vekil".
- 5 dakikalık demo: kampüs akışı → K1 anomalisi → AI açıklamalı Telegram uyarısı → "Sor" ile kök neden sorgusu → AI arama → Prometheus gecikme kanıtı.

**Bitti ölçütü:** Tek komut `make verify` derleme, birim, parite, `ttyt-api` testleri ve benchmark'ı koşar ve sıfır kodla biter.

---

## Sıra ve bağımlılıklar

```
A (4.3 geçişi) ─┬─> B (adlandırma, lisans) ─> C (arayüz, kapatma) ─> D (kendi özellikler)
                └─> F (yerel AI altyapısı) ─> G (AI özellikleri) ─> E1/G4 (rapor) ─> H
```

B ile F, A bittikten sonra paralel yürüyebilir, çünkü dokundukları dosyalar ayrı. E2, B1'den sonra her an yapılabilir.

## Kaynaklar

- taban platform ve PE farkı: https://thingsboard.io/ce-vs-pe-diff/
- "One taban platform" duyurusu (4.4 lisansı, 4.3 destek tarihi): https://thingsboard.io/blog/one-thingsboard-source-available/
- 4.3 sürüm notları: https://thingsboard.io/blog/thingsboard-4-3-alarm-rules-2-0-enhanced-calculated-fields-api-keys-and-more/
- 4.4 sürüm notları: https://thingsboard.io/blog/thingsboard-4-4/
- AI modelleri ve yerel Ollama: https://thingsboard.io/docs/user-guide/ai-models/ , https://thingsboard.io/docs/user-guide/local-ai-ollama/
- Aktarım ayarları: https://thingsboard.io/docs/user-guide/install/coap-transport-config/
