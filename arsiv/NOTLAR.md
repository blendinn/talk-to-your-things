# Capstone Çalışma Notları — Gelişmiş IoT Platformu (taban platform tabanlı, Plan A)

Bu dosya yapılan işlerin kaydıdır: ne yapıldı, neden, nasıl tekrar üretilir, ne bulundu.
Hocaya anlatım için **Bölüm 13**'te kısa konuşma metni ve olası sorular var.
Son güncelleme: 2026-11-22 (Faz 4). İlk kurulum ve inceleme: 6–7 Kasım 2026.

---

## 1. Proje kararı

- **Konu:** Gelişmiş bir IoT platformu geliştirmek. Yerel üniversite capstone projesi, satış veya ticari amaç yok.
- **Hocanın isteği:** taban platform deposunu kullanarak benzer bir proje yapmak ve üzerine geliştirme eklemek.
- **Seçilen yol: Plan A.** taban platform `v4.4.0.2` kaynağını fork edip üstüne kendi modüllerimizi eklemek.
- **Elenen yol: Plan B (sıfırdan platform).** taban platform'un yaklaşık 29 bin commit'i ve ~57 MB kaynak kodu var, 10 yıllık bir iş. Capstone süresine sığmaz.
- **Strateji:** "Az ama derin". Çekirdekte olmayan özellikleri ekleyip **ölçülebilir** sonuçlar üretmek.

## 2. Lisans bulguları

- **4.4 ve sonrası: BUSL 1.1** (Business Source License, source-available). **4.3 ve öncesi: Apache 2.0.** Her 4.4+ sürümü yayımlandıktan 4 yıl sonra Apache 2.0'a döner (4.4.0 için 29 Eylül 2030).
- **Ücretsiz üretim kullanımı:**
  - Ticari amaç yoksa en fazla 1.000 cihaz.
  - Ticari amaç varsa en fazla 100 cihaz ve tek sunucu.
  - Lisans metni, akredite bir eğitim kurumunun kâr amacı gütmeyen kullanımını "Commercial Purpose" tanımının dışında tutuyor. Capstone bu kapsama giriyor olmalı.
- **"Powered by taban platform" etiketi** arayüzde kalmak zorunda. White-label ticari lisans ister.
- **Lisans anahtarı:** Üretimde gerekli. Geliştirme ve test için gerekmez. Anahtarsız mod `NON_PRODUCTION_USE=true`: 30 gün kümülatif çalışma süresi, filigran, white-label yok, cihaz kotası sınırsız (yapılandırma yorumu ve günlük satırından doğrulandı).
- **Kaynak dosya başlıkları karışık:** `Apache-2.0 AND BUSL-1.1` ve `BUSL-1.1` (iki dosyada görüldü, tüm kaynak taranmadı). Hocaya sorulacak: yeni dosyalara hangi başlık.
- **CLA:** Upstream'e PR göndermek için gerekli. Fork'ta gerekmez.
- **Sonuç:** Capstone (eğitim, ticari değil) için uygun. Sponsorlu ya da ticari kullanım olursa 100 cihaz sınırı geçerli olur. Bu bilgiler üreticinin sayfalarından özetlendi, hukuki tavsiye değil.

## 3. Ortam ve kurulum kaydı

- **Makine:** Windows 11, 31,8 GB RAM (WSL'e 15,9 GB görünüyor). Docker yok, Windows'ta Java 8 var.
- **Kurulum yeri:** WSL2 Ubuntu 24.04. Windows'u kirletmemek için.
- **Paket:** taban platform 4.4.0.2 resmi `.deb` (562,6 MB). SHA-256 `030708714f86…5343930`, GitHub release metadata'sıyla **eşleşti**.
- **Bileşenler:** PostgreSQL (Ubuntu 24.04 paketi), OpenJDK 25.
- **Yapılandırma:** `/etc/thingsboard/conf/thingsboard.conf` (veritabanı parolası rastgele üretildi, burada duruyor). Günlükler `/var/log/thingsboard/` altında.
- **Gizlilik:** `TB_ANONYMOUS_USAGE_REPORTING=false` (varsayılanı açık ve "anonim değil" yazıyor).
- **Demo veri:** Kurulum sihirbazında "Set up a demo tenant" ile yüklendi (tenant, 4 customer kullanıcısı, `thermostat` cihaz profili).
- **Paket dosyası** masaüstüne taşındı: `C:\Users\abdul\Desktop\thingsboard-4.4.0.2.deb`. Çalışması için gerekli değil, yedek.
- **WSL'de ek araçlar:** JDK 25.0.5.1, Maven 3.9.16 (`/opt/maven`, SHA-512 doğrulandı), kaynak kopyaları `/opt/tbsrc/` altında.
- **Tekrar üretim:** `faz0/betikler/kurulum-ozet.sh` (üç ayrı betiğin birleşik özeti, birleşik hâliyle çalıştırılmadı).

### Karşılaşılan sorunlar ve çözümleri

| Sorun | Neden | Çözüm |
|---|---|---|
| `UnsupportedClassVersionError (class file 69)` | 4.4.0.2 jar'ı Java 25 ile derlenmiş. Paket bağımlılıkları ve build dokümanı Java 17'ye izin veriyor (eski). | OpenJDK 25 kuruldu. |
| `--loadDemo` işe yaramıyor | 4.4'te kaldırıldı | Demo veri kurulum sihirbazından yükleniyor. |
| İlk açılışta "Get your free license" ekranı | Lisans anahtarı yok | Üreticinin belgelediği `NON_PRODUCTION_USE=true` modu. |
| `apt` 404 (JDK paketi) | WSL'deki paket listesi 7 Kasım'dan kalmış | `apt-get update`. |
| Betiklerde PowerShell `||` ve `$` ayrıştırma hatası | Kabuk tırnaklama farkı | Komutlar betik dosyasına yazılıp WSL'de çalıştırıldı. |
| Maven build `repo.thingsboard.io` zaman aşımı | Sunucu tarafı erişilemezlik (Bölüm 6) | Çevrimdışı derleme yolu. |

## 4. Kod tabanı incelemesi (v4.4.0.2, sığ klon: 13.872 dosya, 277 MB)

- **Backend (Java):** `application` 156 bin satır kod + 174 bin satır test (614 test dosyası). `common` 167 bin. `dao` 99 bin. `rule-engine` 24 bin + 34 bin test. `rest-client` tek sınıf, 6.549 satır.
- **Arayüz:** `ui-ngx`, Angular 20.3. 384 bin satır TypeScript, 1.336 component dosyası, 106 kural düğümü formu. `ui-ngx/structure.md` rota→kaynak haritası içeriyor.
- **Hazır içerik:** 531 widget tipi (31 paket), 160 SCADA sembolü, 14 çözüm şablonu klasörü, 28 dil.
- **Zekâ tarafı:** 103 kural düğümü sınıfı (soyutlar dahil), 7 calculated field türü, `AI request` düğümü ve 9 AI sağlayıcısı.
- **Yeni "Agents" özelliği:** Hedef makinelerde çalışan ajan, Docker komutuyla otomatik sağlama.
- **Ham çıktılar:** `analiz/` klasöründe (`analysis1-3.txt`, `locale.txt`) ve üretimleri aynı klasördeki betikler.

### Tespit edilen boşluklar (kanıtlarıyla)

1. **Çekirdekte anomali tespiti ve tahmin yok.** Kodda yalnızca Trendz (ayrı, ücretli eklenti) bağlantısı ve tanıtım kartları var. Calculated field türleri: SIMPLE, SCRIPT, GEOFENCING, ALARM, PROPAGATION, RELATED_ENTITIES_AGGREGATION, ENTITY_AGGREGATION. Toplama fonksiyonları yalnızca MIN, MAX, SUM, AVG, COUNT, COUNT_UNIQUE.
2. **Bildirim kanalları sınırlı:** WEB, EMAIL, SMS, SLACK, MICROSOFT_TEAMS, MOBILE_APP. Telegram, Discord, WhatsApp kodda yok. `monitoring` servisi yalnızca Slack'e bildiriyor.
3. **Arayüzde birim test yok:** `ui-ngx` içinde 0 `*.spec.ts` / `*.test.ts`, `package.json`'da test çerçevesi yok.
4. **Türkçe çeviri %87,7:** 13.493 anahtardan 1.666'sı eksik (agent 616, iot-hub 235, subscription 130, solution-creator 121, setup 79…).
5. **Gözlemlenebilirlik hazır değil:** Prometheus uç noktası varsayılan kapalı, ana repoda Grafana'ya dair dosya yok.
6. **Performans verisi eksik:** Resmi sayfada yalnızca tek sunucu testleri var, gecikme ölçümü yok.
7. **Fırsat:** Çözüm şablonlarının veri üretecinde `EVENT` stratejisi anomali değeri ve anomali olasılığı tanımlayabiliyor (bağımsız kullanılabilirliği doğrulanmadı).

### Seçilen paket (3 çekirdek modül + 2 yan görev)

- **Modül 1 — Anomali tespiti** (Kademe 0 → 1 → 2), etiketli veriyle ölçülecek.
- **Modül 2 — Akıllı Kampüs çözüm şablonu ve özel widget'lar.**
- **Modül 3 — Yük/gecikme ölçümü ve gözlemlenebilirlik.**
- **Yan görevler:** Telegram bildirimi (küçük sürüm), Türkçe yerelleştirme.

## 5. Faz 0 — Çekirdeğe dokunmadan özel kural düğümü yükleme kanıtı

**Hedef:** Çekirdek kodu değiştirmeden özel bir kural düğümünün kurulu taban platform tarafından tanındığını kanıtlamak.

**Yapılanlar (sırasıyla):**
1. Resmi [`rule-node-examples`](https://github.com/thingsboard/rule-node-examples) (`release-4.4` dalı, commit `e44434b`, Apache-2.0) incelendi: 3 örnek düğüm (`check key`, `calculate sum`, `get sum into metadata`) ve 7 KB'lık arayüz paketi. **Kaynak okundu:** ağ, dosya, süreç çalıştırma, `eval` çağrısı yok.
2. Kurulu platformun `extensions` klasörünü taradığı doğrulandı (`LOADER_PATH=/usr/share/thingsboard/conf,/usr/share/thingsboard/extensions`).
3. JDK 25 ve Maven 3.9.16 kuruldu, depo klonlandı.
4. `mvn clean install` **başarısız:** `repo.thingsboard.io` bağlantı zaman aşımı (Bölüm 6).
5. **Çevrimdışı yol:** Üç düğüm, kurulu `thingsboard.jar`'ın içindeki 583 jar ile (çalışma zamanıyla aynı sürümler, Lombok 1.18.46 dahil) `javac --release 25` ile derlendi. Arayüz paketiyle birlikte `custom-nodes-poc.jar` (14,9 KB) oluşturuldu.
6. JAR `/usr/share/thingsboard/extensions/` altına kopyalandı, servis yeniden başlatıldı.

**Sonuçlar (kanıt):**
- taban platform yeniden başlatmadan sonra **63 saniyede** açıldı.
- `component_descriptor` tablosunda satır sayısı **91 → 94**. Yeni satırlar: Filter / `check key`, Transformation / `calculate sum`, Enrichment / `get sum into metadata`.
- Arayüz paketi `/static/rulenode/custom-nodes-config.js` HTTP 200, 7.354 bayt, kaynakla birebir aynı.
- Günlükte düğümlerle ilgili hata yok.

**Arayüz doğrulaması (21 Kasım, Faz 1 sırasında):** Kural zinciri editörünün düğüm paletinde üç özel düğüm de görünüyor: `check key` (Filtre), `get sum into metadata` (Zenginleştirme), `calculate sum` (Dönüştürme). Kural zincirinde değişiklik yapılmadı, düğümler bir zincire eklenip çalıştırılmadı.

**Doğrulanmayanlar:** Birim testleri, bağımlılık sürüm denetimi ve lisans başlığı kontrolü (Maven gerektiriyor). Düğümlerin gerçek bir mesaj akışında çalıştırılması.

**Kanıt dosyaları:** `faz0/ciktilar/p0-offline-poc-cikti.txt`, `faz0/ciktilar/p0-maven-hata.txt`, ekran görüntüleri `faz0/ciktilar/ui-ozel-dugum-check-key.jpg` ve `faz0/ciktilar/ui-ozel-dugumler-palet-sum.jpg`, betikler `faz0/betikler/`.

## 6. Proje riski: taban platform'un kendi Maven sunucusuna bağımlılık

- `repo.thingsboard.io` (54.69.119.201) 21 Kasım'da **erişilemiyordu:** Windows ve WSL'den zaman aşımı, başka bir ağdan yapılan denemede bağlantı reddedildi. Yani sorun yerel ağda değil, sunucu tarafında.
- Ana depo (`v4.4.0.2`) dört artifact için bu sunucuya muhtaç, **Maven Central'da yok (404):** taban platform'un langchain4j fork'u (`org.thingsboard.langchain4j:langchain4j-bom:1.16.1-TB1`), AI istemci kütüphanesi (`org.thingsboard.ai:common:2.1.6`), PE istemcisi (`thingsboard-pe-client:4.4.0`) ve `org.thingsboard:tbel:1.2.10`.
- **Sonuç:** Sunucu kapalıyken ne örnek proje ne ana depo Maven ile derlenebiliyor.
- **Önlem:** Sunucu açıkken `mvn dependency:go-offline` çalıştırıp `~/.m2` klasörünü yedeklemek. Çevrimdışı çalışma yolu olarak platformun kendi `thingsboard.jar`'ındaki jar'larla derleme (Faz 0'da denendi, çalışıyor).

## 7. Faz 1 — Veri hattı + Kademe 0 anomali tespiti

**Hedef:** Çekirdek koda dokunmadan, yalnızca platformun *calculated field* (CF) ve TBEL betik özellikleriyle çalışan bir anomali tespit hattı kurmak ve başarısını etiketli veriyle **ölçmek**. Bu, Kademe 1 (Java kural düğümü) için taban çizgisidir.

**Tasarım**
- **Veri:** Sentetik sıcaklık sinyali: günlük sinüs (22 °C ± 4), Gauss gürültüsü (σ = 0,3), 3 gün, 1 dk aralık = 4.320 örnek. 16 enjekte anomali olayı: 6 *spike*, 4 seviye kayması (*level shift*), 3 sürüklenme (*drift*), 3 sensör donması (*stuck*). 684 örnek etiketli (%15,8). Sabit tohum (`20261121`), her örneğin gerçek (*ground truth*) etiketi var. Üreteç: `faz1/generate_data.py`.
- **Platform kurulumu** (`faz1/setup_platform.py`, REST API ile, tekrar çalıştırılabilir):
  - Cihaz profili `capstone-anomaly`, cihaz `anomaly-sensor-01`.
  - **CF 1 (SCRIPT) "K0 anomaly score":** iki `TS_ROLLING` argüman (son 61 örnek, son 10 örnek). `zscore = (son değer − pencere ortalaması) / pencere std`, eşik 3,0. Son 10 örneğin std'si 0,01'in altındaysa "donma" (`flat`). Çıktılar: `zscore`, `wstd`, `flat`, `anomaly`. Çıktı stratejisi `IMMEDIATE`, `processCfs = true` (sonraki CF tetiklensin diye). Çıktının zaman damgası son girdinin zamanı (`ctx.latestTs`).
  - **CF 2 (ALARM) "Temperature anomaly K0":** `anomaly > 0,5` ise MAJOR alarm, `≤ 0,5` ise alarmı temizle.
- **Veri yayını** (`faz1/publish_data.py`): cihazın HTTP telemetri ucuna, örnek başına bir mesaj, her biri kendi (geçmiş) zaman damgasıyla.
- **Değerlendirme** (`faz1/evaluate.py`):
  - Nokta bazlı kesinlik, duyarlılık ve F1.
  - Olay bazlı tespit oranı (olay bitişinden sonra 5 örnek tolerans), tespit gecikmesi, yanlış alarm olayı sayısı.
  - **Parite testi:** platformun CF çıktısı ↔ aynı algoritmanın Python karşılığı.
  - Eşik taraması ve basit bir EWMA karşılaştırması.

**Deneyler ve bulgular (yolda öğrenilenler)**
1. **Canlı akışta CF çıktı kaybı.** Tek cihaz, iki argümanlı SCRIPT CF. 18 msg/sn'de 150 örnekten 34'ü (%23) için çıktı üretilmedi. 10 msg/sn'de 100 örnekten 4'ü (%4), 5 msg/sn'de 100 örnekten 0'ı. Eksikler dağınık tekil örneklerdi. Yorum (doğrulanmadı): CF motoru aynı cihazdan hızlı gelen güncellemeleri birleştiriyor olabilir. **Sonuç:** Tek cihazdan yüksek frekanslı akışta CF her örneğin değerlendirilmesini garanti etmiyor. Bu, her mesajı işleyen kural motoru düğümü (Kademe 1) için gerekçe.
2. **CF yeniden işleme (reprocessing).** `GET /api/calculatedField/{id}/reprocessAndWait?startTs&endTs` ile saklı ham telemetri CF'den sırayla geçirilebiliyor: 350 örnek 1,6 sn'de işlendi, 0 eksik. Değerlendirmeyi bu yolla deterministik yaptık.
3. **Rolling argüman semantiği (kaynaktan doğrulandı):** `std()` popülasyon standart sapması (n'e bölünür). Pencere, son kaydın zamanına göre kesiliyor (şimdiye göre değil), bu yüzden geçmişe dönük yükleme çalışıyor. Varsayılan sınırlar: argüman başına en fazla 1.000 nokta, CF başına en fazla 10 argüman.
4. **Aynı anahtara iki ayrı rolling argüman** (farklı `limit`) tanımlamak çalıştı.

**Sonuçlar** (tam rapor: `faz1/results/faz1-sonuclar.md`, ham: `faz1-sonuclar.json`)

- **Parite testi: geçti.** Platformdaki CF çıktısı ile aynı algoritmanın Python karşılığı birebir uyuşuyor: 4.320/4.320 örnek için çıktı, en büyük |Δz| = 2,8e-13, `anomaly` ve `flat` bayraklarında 0 fark. Yani CF doğru uygulandı ve eşik taraması çevrimdışı güvenle yapılabiliyor.
- **Ana sonuç (z ≥ 3 + donma kuralı):**
  - Nokta bazlı: kesinlik **0,78**, duyarlılık **0,21**, F1 **0,33**.
  - Olay bazlı: **14/16** olay tespit edildi (spike 6/6, seviye kayması 4/4, sürüklenme 1/3, donma 3/3).
  - Medyan tespit gecikmesi 0 dk (donma 8 dk, 16 numaralı sürüklenme 112 dk).
  - Yanlış alarm olayı: 18 (günde 6,1).
- **Eşik taraması:**

  | Eşik (z) | Olay tespiti | Yanlış alarm olayı / gün | Nokta duyarlılığı |
  |---|---|---|---|
  | 2,5 | 16/16 | 26,0 | 0,25 |
  | **3,0** | 14/16 | 6,1 | 0,21 |
  | 3,5 | 14/16 | 1,4 | 0,19 |
  | 4,0 | 11/16 | 0,3 | 0,18 |
  | 5,0 | 7/16 | 0,3 | 0,18 |

- **Donma kuralının katkısı:** Yalnızca z-skoruyla nokta F1 0,06. Donma olayları ancak bittikten sonraki geri dönüş sıçramasında yakalanıyor (gecikme 53–57 dk, yani olay uzunluğu kadar; 3. donma hiç yakalanmadı). Donma kuralıyla 8 dk.
- **Basit karşılaştırma (EWMA, ayarsız):** duyarlılık 0,44 ama kesinlik 0,18, 11 yanlış alarm olayı (3,7/gün). Basit bir yöntemin kendiliğinden daha iyi olmadığını gösterir. Bu yöntem ayarlanmadı.
- **Alarmlar:** ALARM CF 26 alarm üretti (hepsi sonradan temizlendi, başlangıç zamanları verinin zamanıyla hizalı). Tam çıktı serisinde 44 ardışık bayrak öbeği var. Fark, canlı akışta atlanan çıktılardan kaynaklanıyor olabilir (doğrulanmadı). Yeniden işlemeden sonra alarm sayısı değişmedi (26).
- **Canlı akış ölçümü:** ~23 msg/sn ile yüklerken 4.320 örneğin 3.836'sı (%88,8) için CF çıktısı üretildi. Kalan 484 çıktı yeniden işleme ile 2,1 sn'de tamamlandı.

**Yorum: Kademe 1 için kanıta dayalı gerekçe**
1. Kademe 0 olayı *fark ediyor* ama süresini ve kapsamını kaçırıyor: kalıcı anomalilerde yalnızca kenar noktalar işaretleniyor (nokta duyarlılığı her eşikte ≤ 0,25).
2. Yavaş sürüklenmeleri kaçırıyor (3'ün 2'si): pencere sürüklenmeye uyum sağlıyor.
3. Eşik, kesinlik ile duyarlılık arasında zorunlu bir ödünleşim yaratıyor: 2,5'te günde 26 yanlış alarm, 4'te 11/16 olay.
4. Canlı akışta CF çıktıları atlanabiliyor.
- **Kademe 1 hedefi:** Mevsimsellik farkındalıklı artık (*residual*) ve kalıcılık/CUSUM tabanlı sürüklenme tespiti, her mesajı işleyen kural düğümü olarak. Aynı veri ve aynı ölçüm betiğiyle F1 ve yanlış alarm oranını karşılaştırmak.

**Sınırlamalar:** Tek sentetik veri seti (3 gün, tek cihaz, sabit tohum), gerçek veri değil. Pencere ve eşikler ayarlanmadı. Nokta bazlı metrik uzun anomalileri cezalandırır. Olay bazlı metrik toleranslı olduğu için donma gibi olaylarda sonradan yakalamayı da sayabilir (bu yüzden "yalnızca z" satırı ayrıca verildi).

**Arayüz gözlemleri** (`faz1/results/ui-en-son-telemetri.jpg`)
- Cihazın son telemetri tablosunda `temperature`, `zscore`, `wstd`, `flat`, `anomaly` görünüyor.
- Arayüz Türkçe açıldı. Kenar menüde "Monitor", "Devices & assets", "Customers & users", "Notifications" gibi başlıklar İngilizce kalmış: Bölüm 4'teki Türkçe çeviri eksiğinin canlı kanıtı.
- Sayfalardaki "Development mode" filigranı `NON_PRODUCTION_USE` modunu gösteriyor.
- Cihaz sayfasındaki "Hesaplanmış alanlar" sekmesi boş görünüyor, çünkü CF'ler cihaz değil **cihaz profili** düzeyinde tanımlı. Cihaz sayfasındaki "Alarmlar" sekmesi varsayılan "Aktif" filtresinde boş, çünkü 26 alarmın hepsi temizlenmiş durumda.

**Tekrar üretme** (WSL içinde, `faz1/` klasöründen; bağlantı bilgileri `config.local.env` içinde, bu dosyayı herkese açık depoya koyma):

```bash
python3 generate_data.py                       # etiketli veriyi üretir (data/)
bash wsl-run.sh setup_platform.py              # profil, cihaz, 2 CF
bash wsl-run.sh publish_data.py --rate 25      # ham veriyi cihaza yükler
bash wsl-run.sh reprocess.py                   # CF'yi sırayla yeniden işletir (eksiksiz çıktı)
bash wsl-run.sh evaluate.py                    # results/faz1-sonuclar.md
```

**Platformdaki varlıklar:** cihaz profili `capstone-anomaly`, cihaz `anomaly-sensor-01`, CF'ler `K0 anomaly score` (SCRIPT) ve `Temperature anomaly K0` (ALARM).

## 8. Faz 2 — Kademe 1: mevsimsellik farkındalıklı Java kural düğümü

**Hedef:** Faz 1'in taban çizgisinin ölçülen zayıflıklarını (kalıcı anomalilerin yalnızca kenarlarının işaretlenmesi, sürüklenmelerin kaçırılması, yanlış alarm, canlı akışta çıktı kaybı) gidermek ve sonucu **aynı veri ve aynı ölçüm betiğiyle** karşılaştırmak.

**Tasarım** (ayrıntı: `faz2/anomaly-node/README.md`, referans gerçekleme: `faz2/k1_reference.py`)
- **Taban çizgisi:** Günlük periyotlu harmonik regresyon, özyinelemeli en küçük kareler (RLS, unutma çarpanı 0,999) ile çevrimiçi öğrenilir.
- **Artık ve kurallar:** Artığın üstel ağırlıklı ortalama/varyansıyla z-skoru (α = 0,02). Kurallar: nokta (|z| ≥ 4), seri (|z| ≥ 3, art arda 3 örnek), CUSUM (k = 0,5, h = 8), donma (son 10 örneğin std'si < 0,01).
- **Taban çizgisi donması:** İşaretlenen örneklerde model güncellenmez, böylece kalıcı anomaliler süreleri boyunca işaretli kalır (360 örnekten uzun işaretlemede öğrenme yeniden başlar). İlk 360 örnek ısınma süresi.
- **Parametreler hiç ayarlanmadı.** Varsayılanlar herhangi bir ölçümden önce belirlendi, tek istisna: `alpha` tasarım sırasında, ölçüm yapılmadan 0,05'ten 0,02'ye çekildi. Her veri seti bir kez koşturuldu.
- **Veri setleri:**
  - **A (tasarım):** Faz 1'deki veri.
  - **B (held-out):** farklı tohum (777), gürültü 0,4, genlik 3,0, faz 5 sa. Algoritma ve parametreler sabitlendikten sonra üretildi.
  - **C (model uyumsuzluğu):** ikinci harmonik (1,2 °C) eklenmiş, mevsimsellik tek sinüs değil (tohum 4242, gürültü 0,35, genlik 3,5, faz 3 sa).
- **Gerçekleme:** `AnomalyDetector` (saf Java, taban platform'dan bağımsız) ve `TbAnomalyDetectionNode` (+ yapılandırma sınıfı, ANALYTICS türü). Python referansı aynı adımları aynı sırayla yapar.

**Doğrulama**
- **9 JUnit testi geçti** (JUnit konsol başlatıcısı 6.1.3, Maven Central'dan indirildi, SHA-1 doğrulandı): ısınma, temiz seri, spike, seviye kayması süresi ve temizlenmesi, sürüklenme ve CUSUM, donma, maksimum işaret süresi sonrası yeniden öğrenme, determinizm, geçersiz parametre.
- **Java ↔ Python parite testi geçti:** A, B, C (1 harmonik) ve C (2 harmonik) için her birinde 4.320 örnek, en büyük |Δz| ≤ 6,3e-12, bayrak ve kural farkı 0.
- **Platformda uçtan uca:**
  - Düğüm JAR'ı (13 KB) `extensions` klasörüne kopyalandı, servis 46 sn'de açıldı, `component_descriptor` 94 → 95 (`anomaly detection`, ANALYTICS).
  - "K1 anomaly chain" REST ile kuruldu (Message Type Switch → ham telemetri kaydı; Message Type Switch → anomaly detection → K1 çıktılarının kaydı), `capstone-anomaly-k1` profili ve iki cihaz: `anomaly-sensor-k1-a` (A) ve `anomaly-sensor-k1-b` (B).
  - Veriler iki cihaza aynı anda, her biri ~20 msg/sn ile gönderildi.
  - **Tamlık:** iki cihazda da 4.320/4.320 çıktı. Faz 1'de K0 CF'si canlı akışta çıktıların %11'ini kaybediyordu; düğüm yolunda kayıp yok (nedenini doğrulamadık).
  - **Platform ↔ Python paritesi:** A ve B'de bayrak ve kural farkı 0, |Δz| ≤ 4,4e-13.
- **Arayüz kanıtı:** `faz2/results/ui-k1-kural-zinciri.jpg` (K1 anomaly chain editörde, düğüm "Analitik" renginde).

**Sonuçlar** (çevrimdışı ve platform sonuçları aynı; tam tablolar `faz2/results/karsilastirma-cevrimdisi.md` ve `e2e-platform.md`)

| Veri seti | Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | Yanlış alarm olayı / gün |
|---|---|---|---|---|---|---|
| A (tasarım) | K0 (z-skoru) | 0,78 | 0,21 | 0,33 | 14/16 | 6,1 |
| A (tasarım) | **K1** | 0,92 | 0,89 | **0,90** | 16/16 | 1,4 |
| B (held-out) | K0 | 0,78 | 0,20 | 0,32 | 15/16 | 5,7 |
| B (held-out) | **K1** | 0,65 | 0,73 | **0,68** | 15/16 | 2,4 |
| C (model uyumsuzluğu) | K0 | 0,76 | 0,16 | 0,27 | 15/16 | 3,4 |
| C (model uyumsuzluğu) | K1 (1 harmonik) | 0,27 | 0,84 | **0,41** | 14/16 | 6,4 |
| C (model uyumsuzluğu) | K1 (2 harmonik) | 0,94 | 0,90 | **0,92** | 15/16 | 0,7 |

İlk günden (ısınma ve öğrenme dönemi) sonraki bölgede (indeks ≥ 1440): A'da K1 F1 0,89 (K0 0,26), B'de K1 F1 0,85 (K0 0,43), C'de K1 (2 harmonik) F1 0,91 (K0 0,29).
Sürüklenme (nokta duyarlılığı): A'da K1 %81 (K0 %0; tespit gecikmesi 13–20 dk), B'de K1 %41 (ilk günden sonra %67), K0 neredeyse hiç.

**Bulgular ve yorum**
1. **K1, K0'ı aynı aileden verilerde (A ve B) belirgin biçimde geçiyor.** Kazanç, kalıcı anomalilerin süreleri boyunca işaretlenmesinden (A'da seviye kayması %100, sürüklenme %81) ve sürüklenmelerin yakalanmasından geliyor.
2. **A'daki sonuç tasarım verisi olduğu için iyimser.** Held-out B'de F1 0,68'e düşüyor. `faz2/results/yanlis-alarm-analizi.md` olayları listeliyor: B'nin ilk sürüklenmesi (idx 181–292) ısınma süresine denk geldiği için kaçırıldı. İlk günde iki uzun yanlış alarm (80 ve 142 örnek) oluştu; nedeni büyük olasılıkla ısınma döneminde modelin sürüklenmeden etkilenmesi (doğrulanmadı). Daha yüksek gürültü (0,4) sürüklenme tespitini de zorlaştırdı (nokta duyarlılığı %41). İlk günden sonra F1 0,85.
3. **Model uyumsuzluğunda K1 çöküyor.** C'de tek harmonikle F1 0,41, kesinlik 0,27 (19 yanlış alarm olayı, bazıları 100–250 örnek) ve K0'ın kesinliğinden (0,76) bile kötü. Olası açıklama (doğrulanmadı): mevsimsel artık kalıcı sapma yaratıyor ve işaretli noktalarda model donduğu için hata kendini besliyor (maksimum işaret süresi dolana kadar). 2 harmonikle F1 0,92. **Dikkat:** 2 harmonik ayarı C'de başarısızlık görüldükten sonra seçildi (C'yi biz ürettik, 2. harmonik bilgisi önceden vardı). Gerçek veride harmonik sayısını seçmek için bir tanı gerekir (ör. artığın otokorelasyonu). Bu açık bir sınırlama.
4. **Isınma dönemi bedeli:** İlk 6 saatte gerçekleşen anomaliler kaçırılıyor (B #1, C #1) ve taban çizgisini bozabiliyor.
5. **Platform davranışı:** Düğüm yolu her mesaj için çıktı üretti (4.320/4.320), CF yolu canlı akışta %88,8'ini.

**Sınırlamalar:** Veriler hâlâ sentetik ve aynı üreteç ailesinden. Üç veri seti, her biri tek koşturma, güven aralığı yok. Gerçek veride parametre ayarı gerekecek. Cihaz durumu bellekte (servis yeniden başlayınca ısınma yeniden başlar). Düğümün arayüz formu yok (JSON editörü). Maven derlemesi doğrulanmadı (`pom.xml` uyarlandı ama derlenmedi). Düğüm sınıfı için `TbContext` sahtelemeli birim test yok (algoritma ayrı sınıfta test edildi, düğüm platformda uçtan uca doğrulandı).

**Tekrar üretme** (WSL, `capstone/` altından):

```bash
cd faz1
python3 generate_data.py --out data_b --seed 777 --noise 0.4 --amp 3.0 --phase-h 5
python3 generate_data.py --out data_c --seed 4242 --noise 0.35 --amp 3.5 --phase-h 3 --h2 1.2
cd ../faz2
python3 compare_offline.py                          # çevrimdışı karşılaştırma (A, B, C)
bash anomaly-node/build-offline.sh                  # derle + 9 test + parite + JAR
bash anomaly-node/deploy-k1.sh                      # kur + yeniden başlat
bash ../faz1/wsl-run.sh setup_k1_platform.py        # zincir, profil, iki cihaz
bash ../faz1/wsl-run.sh ../faz1/publish_data.py --dir data --token-file device_token_k1_a.local --rate 25
bash ../faz1/wsl-run.sh ../faz1/publish_data.py --dir data_b --token-file device_token_k1_b.local --rate 25
bash ../faz1/wsl-run.sh evaluate_k1_platform.py     # results/e2e-platform.md
```

**Platformdaki varlıklar:** kural zinciri `K1 anomaly chain`, cihaz profili `capstone-anomaly-k1`, cihazlar `anomaly-sensor-k1-a` ve `anomaly-sensor-k1-b`. **Kanıt dosyaları:** `faz2/results/` (karşılaştırma, uçtan uca, yanlış alarm analizi, `build-offline-cikti.txt`, ekran görüntüsü).

## 9. Faz 3 — Akıllı Kampüs: çok cihazlı uçtan uca senaryo, pano ve özel widget

**Hedef:** Faz 2'nin düğümünü gerçekçi, çok cihazlı bir senaryoda (akıllı kampüs) uçtan uca kullanmak: varlık hiyerarşisi, cihazlar, kural zinciri, alarmlar, bina ve kampüs toplamları, pano ve özel widget.

**Kapsam kararı:** Kampüs, platformun yerel "çözüm şablonu" formatında değil, REST ile kurulan tekrar üretilebilir bir **kit** olarak yapıldı. Gerekçe (kaynak kodu okunarak çıkarıldı, denenmedi): çözüm şablonları `solution.json` içeren bir paket olarak kuruluyor ve repodaki `solutions/` klasörü bu paketlerin bileşen kaynağı gibi duruyor; çekirdek `application` modülünü değiştirmek ise Maven sunucusu kapalı olduğu için derlenemiyor.

**Kurulum** (`faz3/setup_campus.py`, `faz3/setup_dashboard.py`; REST ile, tekrar çalıştırılabilir)
- **Varlıklar:** `Kampüs` (profil Campus) ve üç bina `A Blok`, `B Blok`, `Yurt` (profil Building), "Contains" ilişkileriyle.
- **Cihazlar:** 12 cihaz. Her binada 2 ortam sensörü (`temperature`, `humidity`, `co2`, `occupancy`), 1 enerji sayacı (`power_kw`, `energy_kwh`) ve 1 su sayacı (`flow_lpm`, `volume_m3`). Üç cihaz profili, varsayılan kural zinciri `Campus K1 chain`.
- **Kural zinciri:** ham telemetri kaydı + üç `anomaly detection` düğümü (`temperature`, `power_kw`, `flow_lpm`) → K1 çıktılarının kaydı.
- **Calculated field'lar:**
  - ALARM: `Temperature anomaly (K1)`, `Power anomaly (K1)`, `Water flow anomaly (K1)` (K1 çıktısından) ve `High CO2` (> 1000 ppm, ≤ 900'de temizlenir).
  - RELATED_ENTITIES_AGGREGATION: bina gücü, bina su akışı, kampüs gücü.
- **Pano "Akıllı Kampüs":** kampüs gücü değer kartı, bina bazında güç grafiği, üç özel widget (A-101 sıcaklık, A Blok güç, A Blok su akışı) ve alarm tablosu. [Ekran görüntüsü](faz3/results/ui-kampus-panosu.jpg).
- **Özel widget "Anomali zaman çizgisi"** (`faz3/widgets/anomaly_timeline.js`, saf DOM/SVG, derleme gerektirmez): ölçüm, taban çizgisi (kesikli) ve anomali bantları/noktaları. Widget paketi `Capstone Akıllı Kampüs`, tam FQN `tenant.capstone_anomaly_timeline`.

**Simülasyon** (`faz3/campus_sim.py`)
- 12 cihaz × 4 gün × 10 dk = 576 örnek/seri. Doluluk profilleri (ders binası, laboratuvar, yurt) enerji, su, sıcaklık ve CO2'yi sürüyor. Günlük yük değişimi %4 (σ). Tüm günler hafta içi gibi (hafta sonu etkisi yok).
- 13 etiketli anomali olayı, izlenen 3 anahtarda: 5 sıcaklık, 4 güç, 4 su akışı. Türler: spike 6, seviye kayması 4, sürüklenme 2, donma 1.

**Algoritma değişikliği (Faz 2 düğümüne ek)**
- **İlk kampüs denemesi** (önceden seçilen ayar: harmonik taban, 3 harmonik, ısınma 36 örnek): geliştirme verisinde F1 **0,20**, 47 yanlış alarm olayı; bunların 18'i yerel saat 07'de (sabah rampası).
- **Neden:** Ders ve yurt yükleri plato + rampa biçimli, birkaç harmonik keskin geçişleri taşıyamıyor; işaretlenen noktalarda model donduğu için yanlış alarmlar uzuyor.
- **Çözüm:** Düğüme **"hat" tabanı** eklendi (periyodik parçalı doğrusal profil, 24 düğüm, RLS ile öğrenilir). Java + Python + 2 yeni birim test (toplam 11) + parite testi. Faz 2 veri setlerindeki sonuçlar ve pariteler değişmedi. Kampüste 12 seri × 2 veri seti: |Δz| = 0, bayrak farkı 0.
- **Ayar seçimi:** Geliştirme verisi S1'de 9 varyant denendi (`faz3/results/sweep-gelistirme-verisi.txt`):

  | Varyant (S1) | Olay | Kesinlik | Duyarlılık | F1 | Yanlış alarm olayı |
  |---|---|---|---|---|---|
  | K0 (z-skoru) | 10/13 | 0,03 | 0,07 | 0,04 | 85 |
  | K1 harmonik, 3 harmonik (önceden seçilen) | 13/13 | 0,11 | 0,92 | 0,20 | 47 |
  | **K1 hat, 24 düğüm, ısınma 144 (seçilen)** | 13/13 | 0,29 | 0,87 | **0,44** | 16 |
  | K1 hat, 24 düğüm, ısınma 36 | 13/13 | 0,14 | 0,93 | 0,24 | 29 |
  | K1 hat, 48 düğüm, ısınma 144 | 12/13 | 0,19 | 0,63 | 0,30 | 11 |
  | hat 24/144, lambda 0,99 | 12/13 | 0,22 | 0,63 | 0,33 | 14 |
  | hat 24/144, lambda 0,98 | 12/13 | 0,23 | 0,48 | 0,31 | 13 |
  | hat 24/144, alpha 0,05 | 13/13 | 0,18 | 0,63 | 0,29 | 14 |
  | hat 24/144, lambda 0,99 + alpha 0,05 | 13/13 | 0,22 | 0,62 | 0,32 | 12 |

- **Held-out S2** (tohum 20261201, olay başlangıçları 23 örnek kaydırılmış) ayar seçildikten **sonra** üretildi ve bir kez ölçüldü.

**Sonuçlar** (çevrimdışı ve platform sonuçları aynı; `faz3/results/campus-offline-*.md`, `campus-e2e.md`)

| Veri seti | Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|
| S1 (geliştirme) | K0 | 0,03 | 0,07 | 0,04 | 10/13 | 85 (1,9) |
| S1 (geliştirme) | **K1 (hat)** | 0,29 | 0,87 | **0,44** | 13/13 | 16 (0,4) |
| S2 (held-out) | K0 | 0,09 | 0,21 | 0,13 | 11/13 | 77 (1,8) |
| S2 (held-out) | **K1 (hat)** | 0,69 | 0,89 | **0,77** | 13/13 | 16 (0,4) |

Anahtar bazında K1 F1 değerleri: S1'de sıcaklık 0,81 (0 yanlış alarm), güç 0,29, su akışı 0,44; S2'de sıcaklık 0,76, güç 0,70, su akışı 0,83.

**Platformda uçtan uca (S1 verisi, `faz3/results/campus-e2e.md`)**
- **Tamlık:** 12 cihaza ~60 msg/sn ile gönderilen 6.912 mesajın 6.912'si için K1 çıktısı üretildi, hata 0.
- **Parite:** Platform ↔ Python |Δz| = 0, bayrak farkı 0.
- **Alarmlar:** Toplam 45: `High CO2` 16, `Temperature anomaly (K1)` 5, `Power anomaly (K1)` 8, `Water flow anomaly (K1)` 16. K1 bayrak öbeği sayısı 29 = K1 alarm sayısı 29 (her öbek için alarm üretildi). 13 olayın 13'ü bir alarmlı öbek tarafından kapsanıyor. Alarm başlangıcının doğrudan olay aralığında olduğu olay sayısı 11/13: kalan 2 olay (#9 ve #12), 90 ve 80 dk önce başlamış bir yanlış alarm öbeğinin içinde kaldı.
- **Toplamlar:** Bina gücü ↔ binanın enerji sayacı gücü göreli fark ≤ 1,6e-4 (yuvarlama). Kampüs gücü ↔ üç binanın toplamı: 576 zaman damgasında fark 0,000 kW. Son kampüs gücü 181,05 kW = 41,42 + 64,15 + 75,48.

**Bulgular ve platform notları**
1. **Harmonik taban plato biçimli yüklerde yetersiz** (F1 0,20); hat tabanı ile S1'de 0,44, S2'de 0,77.
2. **S1 ↔ S2 farkı büyük (0,44 ↔ 0,77).** `faz3/results/yanlis-alarm-analizi-gelistirme-verisi.txt`: S1'de hat varyantının 16 yanlış alarmının 12'si 4. günde, 9'u ise 12 örnekten uzun. Olası açıklama (doğrulanmadı): günlük yük seviyesi değişimi (%4) bir günü baştan sona kaydırıyor, taban çizgisi işaretli noktalarda donduğu için yanlış alarm uzuyor. Sonuç, veri gerçekleşmesine duyarlı; her biri tek koşturma olduğu için güvenilirlik aralığı verilemiyor.
3. **Aggregation CF'lerinde geçmişe dönük (backfill) veri tuzağı.** `RELATED_ENTITIES_AGGREGATION` durumu başlangıçta "şimdi" zaman damgalı varsayılan değerle (0.0) açılıyor (debug olayından görüldü); geçmiş zaman damgalı telemetri bu durumu güncellemedi. Başlangıçta hiç çıktı üretilmedi; yalnızca zamanlanmış güncelleme "şimdi" zamanlı 0.0 yazdı. **Çözüm:** zamanlanmış güncellemeyi kapat, veri sonrası noktaları sil, `reprocess` ile geçmişi alttan üste sırayla işle (`faz3/fix_agg.py`). Gerçek zamanlı akışta bu sorunun yaşanmayacağı beklenir (doğrulanmadı).
4. **Alarm CF'si, kural zinciriyle kaydedilen telemetriye tepki veriyor** (K1 çıktılarından ve ham CO2'den alarm üretildi). Alarmın başlangıç zamanı veri zamanı; temizlenme/bitiş zamanı işlem anı.
5. **K1 düğümü hat tabanıyla** 12 cihazda ~60 msg/sn'de çıktı kaybı olmadan çalıştı.

**Sınırlamalar:** Veriler sentetik, 4 gün, hafta sonu etkisi yok, her veri seti tek koşturma, güven aralığı yok. K1 kampüste S1'de F1 0,44, S2'de 0,77. Özel widget veri anahtarlarının sırasını (ölçüm, taban çizgisi, bayrak) varsayıyor, ayar formu yok. Panonun zaman penceresi sabit (geçmiş) aralığa ayarlı. Alarm tablosu widget'ının satırlarını ekranda doğrulayamadım (sayfa kaydırılamadı; ekran görüntüsünde alt iki widget yalnızca kısmen görünüyor), alarm verisi REST ile doğrulandı. Kampüs kiti platformun yerel çözüm şablonu formatında değil.

**Tekrar üretme** (WSL, `capstone/faz3/` altından):

```bash
python3 campus_sim.py --out data --seed 20261122
python3 campus_sim.py --out data_s2 --seed 20261201 --event-shift 23        # held-out; ayar seçiminde kullanılmadı
python3 sweep_campus.py --data data                                        # ayar taraması (yalnızca geliştirme verisi)
python3 evaluate_campus_offline.py --data data --data data_s2
bash ../faz2/anomaly-node/build-offline.sh && bash ../faz2/anomaly-node/deploy-k1.sh   # hat tabanlı düğüm
python3 campus_parity.py
bash ../faz1/wsl-run.sh setup_campus.py
bash ../faz1/wsl-run.sh publish_campus.py                                   # 12 cihaza ~75 sn
bash ../faz1/wsl-run.sh fix_agg.py                                          # toplam CF'leri için (backfill)
bash ../faz1/wsl-run.sh setup_dashboard.py
bash ../faz1/wsl-run.sh evaluate_campus_platform.py
```

**Platformdaki varlıklar:** kural zinciri `Campus K1 chain`, 3 cihaz profili, 2 varlık profili, 4 varlık, 12 cihaz, 7 calculated field, pano `Akıllı Kampüs`, widget `tenant.capstone_anomaly_timeline` ve paketi. **Kanıt dosyaları:** `faz3/results/`.

## 10. Faz 4 — Yük, gecikme ve gözlemlenebilirlik

**Hedef:** Platformun ne kadar yük kaldırdığını, verinin cihazdan arayüze ne kadar sürede ulaştığını ve kendi sağlığını nasıl izlediğini ölçmek; "sadece kaydet", K1 Java düğümü ve K0 calculated field yollarını aynı koşullarda karşılaştırmak (planın 3. modülü). Tüm sonuçlar `faz4/results/yuk-testi-ozet.md` dosyasında; kod ve yöntem `faz4/README.md` içinde.

**Kurulum ve platforma yapılan değişiklikler**
- WSL'e `apt` ile iki istemci kütüphanesi kuruldu: `python3-paho-mqtt` 1.6.1 ve `python3-websocket` 1.7.0 (yalnızca yük üretecinin kullandığı kütüphaneler).
- **Prometheus metrikleri açıldı:** `/etc/thingsboard/conf/thingsboard.conf` sonuna `METRICS_ENDPOINTS_EXPOSE=prometheus` ve `TB_QUEUE_RULE_ENGINE_PROMETHEUS_STATS_ENABLED=true` eklendi (öncesinin yedeği WSL `/opt/tbsrc/thingsboard.conf.faz4-oncesi`). `/actuator/prometheus` kimlik doğrulamasız çalışıyor; JVM, GC, Hikari havuzu ve `ruleEngine_Main_seconds_{count,sum}` serilerini veriyor (kural motoru serileri ilk ileti işlenince görünüyor).
- Deney 3 için `TB_QUEUE_CF_POLL_INTERVAL_MS=100` geçici eklendi ve deney sonunda geri alındı (servis varsayılana döndü).
- Dört yol × 50 cihaz = 200 `load-*` cihazı kuruldu (`faz4/setup_load.py`). Yollar: `min` (profil `capstone-load-min`, kural zinciri `Load min chain`: Message Type Switch → Save Timeseries), `root` (varsayılan profil ve kök zincir), `k1` (Faz 2 zinciri ve düğümü), `cf` (Faz 1 profili: kök zincir + K0 calculated field).

**Yöntem** (`faz4/loadtest.py`)
- **Yük:** MQTT QoS 1, açık döngü (gönderim takvimi sunucu yavaşlasa da sabit), birden çok süreç (GIL sınırını aşmak için). Her koşu 5 sn ısınma + 30 sn ölçüm; koşu başında taban platform sakinleşene kadar beklenir, sonunda sonuçların oturması beklenir.
- **Gecikme:** İletinin zaman damgası = gönderim anı. WebSocket aboneliğine bildirim ulaşınca `varış − damga`. Hepsi aynı makinede (aynı saat). Ham anahtar (`temperature`) ve türetilmiş anahtar (`k1_zscore` / `zscore`) ayrı ölçülür; aradaki fark analizin gecikme maliyetidir.
- **Tamlık:** Pencerede gönderilen ileti sayısına karşı REST ile `agg=NONE` sayılan satırlar (kalıcılık), ayrıca WS bildirim oranı (arayüze itme).
- **Kaynak:** taban platform JVM CPU'su `/proc`'tan, heap/GC ve kural motoru istatistikleri Prometheus'tan.
- **Dört deney:** (1) dört yol × hız merdiveni 50–12.800 ileti/sn, 20 cihaz; (2) cihaz sayısı etkisi (5 ve 50 cihaz); (3) calculated field yoklama aralığı ayarı; (4) gözlemlenebilirlik (aşağıda). Toplam 50 koşu, ~2,25 milyon ölçülen ileti.

**Sonuçlar** (20 cihaz, `faz4/results/e1-tablo.md`, grafik `e1-grafik.png`)

| Yol | Kaldırdığı hız | Türev/son anahtar gecikmesi (ortanca / p99) | Marjinal CPU (ms/ileti) |
|---|---|---|---|
| min (yalnızca kaydet) | 12.800/sn'ye kadar (denenen en yüksek), kayıt %100 | 74 / 149 ms (50/sn); 148 / 210 ms (12.800/sn) | 0,19 |
| root (kök zincir) | 12.800/sn'ye kadar, kayıt %100 (WS 12.800'de kapandı) | 98 / 164 ms (50/sn); 148 / 207 ms (6.400/sn) | 0,21 |
| k1 (K1 düğümü) | 6.400/sn eksiksiz ve ölçülü; 12.800/sn'de kayıt %100 (WS kapandı) | 86 / 172 ms (50/sn); 264 / 379 ms (6.400/sn) | 0,33 |
| cf (K0 calculated field) | **200/sn** (%99,9); 400/sn'de %87,6; 800'de %80,1; 1.600'de %72,2 | 602 / 1.124 ms (50/sn); 691 / 1.195 ms (200/sn); 800/sn'de ortanca 10,8 sn (birikim) | – |

- **Gecikme tabanı ~100–150 ms** ve hızdan neredeyse bağımsız. Büyük olasılıkla SQL zaman serisi toplu yazma gecikmesi (`sql.ts.batch_max_delay` = 100 ms, `sql.ts_latest.batch_max_delay` = 50 ms; `faz4/results/platform-config.txt`). Bu gecikme/verim ödünleşimi yapılandırmayla ayarlanabilir (ayar denenmedi).
- **K1 düğümü**, kök zincire göre ~%60 daha fazla CPU harcıyor (0,33 ↔ 0,21 ms/ileti) ve ham veriyi 400–3.200 ileti/sn aralığında ~50–110 ms daha geç görünür kılıyor. K1 çıktısı ileti başına 5 ek satır yazıyor; gecikme artışının nedeni olabilir, doğrulanmadı.
- **K1 ↔ CF:** K1 düğümü en az 32 kat yüksek hız kaldırıyor ve 50–400 ileti/sn'de ortanca gecikmesi 4–7 kat düşük. Faz 2'deki "CF çıktı kaybı" bulgusunun ölçülmüş karşılığı bu.
- **Deney 2 (`e2-tablo.md`):** CF'nin çıktı tamlığı toplam hıza değil **cihaz başına hıza** bağlı. 400 ileti/sn: 5 cihazda (80/cihaz/sn) %70,9, 20 cihazda (20/cihaz/sn) %87,6, 50 cihazda (8/cihaz/sn) %100. Faz 1'deki tek cihaz bulgusuyla (18–23 ileti/sn'de %11–23 kayıp) uyumlu. Bunun mekanizması araştırılmadı (çıktıların birleştiği varsayımı hâlâ doğrulanmadı). 50 cihazda 800 ileti/sn ve üstü denenmedi.
- **Deney 3 (`e3-tablo.md`):** CF kuyruğunun yoklama aralığı yml'de 1000 ms. 100 ms yapınca 50–200 ileti/sn'de ortanca gecikme 0,60–0,69 sn → 0,20–0,25 sn, p95 1,1 sn → 0,28–0,36 sn oldu; bedeli taban platform'da +0,1–0,2 çekirdek. 400 ve 800 ileti/sn'de tamlık değişmedi (%85,5 ve %79,9). **Sonuç:** yoklama aralığı gecikmeyi belirliyor, verimi değil. Gözlemlenebilirlik → ayar döngüsünün örneği.
- **WebSocket kanalının kendi sınırı var.** 12.800 ileti/sn'de taban platform, oturumu `1008 "Max pending updates limit reached!"` ile kapattı (`server.ws.max_queue_messages_per_session`, varsayılan 1000; kaynak: `TbWebSocketHandler.java`). Kayıt etkilenmedi. Daha düşük hızlarda da bazı koşularda WS bildirim oranı %76–%95'e düştü; bu oranın nedeni araştırılmadı, bu yüzden WS yalnızca gecikme ölçümü için kullanıldı, tamlık için REST sayımı esas alındı.

**Ortam bulgusu: WSL2 sanal makinesi periyodik donuyor.** İlk deneme turunda p99 değerlerinde hep ~3,4 sn'lik tepeler vardı. Nedenini kovalarken istemci tarafında tekdüze saatle duvar saatini karşılaştıran bir kalp atışı iş parçacığı ekledim; ardından boşta bir WSL'de ayrı bir örnekleyici çalıştırdım: **duvar saati her ~35,5 sn'de ~3,1 sn ileri atlıyor, tekdüze saat geride kalıyor** (yük yokken de: ~5 dk'lık izlemede 8 atlama, her biri 3,06–3,58 sn; `faz4/results/saat-atlamasi/`). Yorum: sanal makine her ~35 sn'de ~3 sn kadar donuyor. taban platform JVM'de GC (`gc.log`) ve PostgreSQL kontrol noktaları nedeni değil (ikisi de kontrol edildi). Etkisi: atlama anında yoldaki iletilerin gecikmesi sahte olarak ~3 sn şişiyor. **Düzeltme:** atlama anında uçuşta olan iletileri gecikme istatistiğinden çıkarıyorum (50 koşuda toplam 59.148 bildirim; kayıt sayımı etkilenmiyor), CPU hesabında tekdüze saat kullanıyorum. İlk (düzeltmesiz) tur `faz4/results/ilk-deneme/` altında kanıt olarak duruyor. Atlama nedeni (Windows ana bilgisayarı mı, WSL ayarı mı) bulunamadı; kalıcı çözüm için ölçümün gerçek bir Linux makinede tekrarı gerekir.

**Gözlemlenebilirlik** (Prometheus → taban platform, `faz4/platform_monitor.py`, `setup_monitor.py`)
- Her 5 sn'de Prometheus metrikleri okunup `tb-platform-monitor` cihazına telemetri olarak yazılıyor: JVM çekirdek kullanımı, heap, GC duraklaması, iş parçacığı, Hikari havuzu, kural motoru verimi / hata / ortalama süre, makinenin kalan CPU'su.
- **Pano "Platform İzleme"** (11 widget; ekran görüntüleri `ui-platform-izleme-ust.jpg` ve `-alt.jpg`): bütün deney oturumunun (~50 dk) üç büyük yükselişi (min, root, k1 rampaları; kural motoru en çok ~27 bin ileti/sn, JVM en çok ~4 çekirdek) ve Deney 3'ün yeniden başlatma anı (JVM başlangıç tepesi, iş parçacığı düşüşü) görünüyor.
- **Alarm kuralları** (calculated field, kod yazmadan): `Platform heap yüksek` (heap > %85, büyük) ve `Kural motoru yavaş` (ortalama süre > 1000 ms, kritik). Gerçek yük bu eşiklere ulaşmadı (heap en çok ~%40), bu yüzden yapay değerle sınadım (`test_alarms.py`, `results/alarm-testi.txt`): eşik üstü değer → iki alarm da doğdu; normal değer → ikisi de temizlendi. Alarm tablosu widget'ı satırları gösterdi (`ui-platform-alarmlar.jpg`); Faz 3'te bu widget'ın satırları doğrulanamamıştı, burada doğrulandı.
- Gerçek Prometheus/Grafana için örnek yapılandırma ve PromQL sorguları `faz4/observability/` altında; **çalıştırılmadı** (Prometheus sunucusu kurmadım, yalnızca uç noktayı elle doğruladım).

**Karşılaşılan sorunlar ve düzeltmeler**
1. **`agg=COUNT` yanlış sayıyor:** CF çıktısı `zscore` için COUNT 24, ham satır sayısı 156 verdi (aynı cihaz). Aynı anahtarda tam sayı ve ondalık değer karıştığı düşünülüyor (TBEL'in `0.0` döndürmesi), doğrulanmadı. Tamlık sayımı `agg=NONE` ile yapılıyor.
2. **Doyma ölçütü hatası:** `drain_s` tam 0,0 olunca Python'da "yok" sayılıp her yol iki koşudan sonra "doydu" işaretlendi; ilk tur durdurulup düzeltildi.
3. **Süreç bazında PostgreSQL CPU toplamı güvenilmez** (süreçler gelip gidiyor, negatif değerler çıktı): "makine − taban platform − üreteç" kullanılıyor.
4. **Pano zaman penceresi "Bugün" (takvim aralığı)** olarak çözülüp 2000 nokta sınırı yüzünden boş grafik verdi; "son N dakika" (`realtimeType: 0`) ile düzeldi.
5. **ALARM türü calculated field'lar varsayılan CF listesinde görünmüyor** (`type=ALARM` ile istenmeli); kurulum betiği buna göre tekrar çalıştırılabilir yapıldı.

**Sınırlamalar:** Tek makine (yük üreteci, taban platform ve PostgreSQL CPU'yu paylaşıyor), WSL2'nin periyodik donması, yalnızca 20 cihazlık ana merdiven (5 ve 50 cihaz yalnızca 100 ve 400 ileti/sn'de), sentetik tek tip yük (yalnızca `temperature`), her koşu 30 sn ve tek tekrar (güven aralığı yok). Mutlak hızlar bu makineye özgü; **yollar arası oranlar** daha anlamlı. K1 12.800/sn'de taban platform ve üreteç ikisi de ~4 çekirdeğe dayandı, o uçta makine paylaşımı belirleyici olabilir. Heap `-Xmx1536M` ile çalıştı (ayarlanmadı). Gecikme tabanının nedeni (toplu yazma) yapılandırma değiştirilerek denenmedi. K1 çıktı satırı sayısının gecikmeye etkisi denenmedi.

**Tekrar üretme** (WSL, `capstone/faz4/` altından, root):

```bash
bash ../faz1/wsl-run.sh setup_load.py --devices 50       # 4 yol x 50 cihaz
bash run_all.sh                                          # Deney 1-3, ~1 saat (E3 servisi yeniden başlatır, ayarı geri alır)
bash ../faz1/wsl-run.sh setup_monitor.py --window-min 50 --agg-ms 15000
bash ../faz1/wsl-run.sh platform_monitor.py --interval 5 --duration 600    # izleyici
bash ../faz1/wsl-run.sh test_alarms.py                   # alarm kurallarını yapay değerle sına
python3 report.py --label ana --title "Deney 1" --out results/e1-tablo.md --png results/e1-grafik.png
```

**Platformdaki varlıklar:** 200 `load-*` cihazı, profiller `capstone-load-min` ve `capstone-platform-monitor`, kural zinciri `Load min chain`, cihaz `tb-platform-monitor`, 2 alarm CF'si, pano `Platform İzleme`. **Kanıt dosyaları:** `faz4/results/` (`runs.jsonl`, tablolar, grafik, ekran görüntüleri, `platform-config.txt`, `ilk-deneme/`).

## 10b. Faz 5 — Arayüz adı, Telegram düğümü, Türkçe yerelleştirme

**Durum:** Üç iş de yapıldı (Türkçe çeviride `agent` bölümü hariç; aşağıya bakın). Notların diğer bölümleri (özet, envanter tablosu, hocaya anlatım) Faz 5 için henüz güncellenmedi.

**0) Lisans / 30 gün sınırı (kullanıcı sordu).** `thingsboard.yml`: lisanssız mod "30 gün birikimli çalışma süresinde sunucuyu kapatır, o zamana dek filigranlı ve white-labeling'siz çalışır; lisans anahtarı her zaman önceliklidir". 22 Kasım'da ~3,5 gün kullanılmıştı; süre yalnızca sunucu çalışırken işliyor, veriler silinmiyor. Sınırı yamalamadım (lisans denetimini aşmak olur). Kalıcı çözüm: taban platform lisans portalından ücretsiz anahtar (arayüz metinleri "Sonsuza dek ücretsiz, kredi kartı gerekmez" diyor; hesap açmak kullanıcının işi). Anahtarı uygulamaya girmenin en kolay yolu arayüz: **sistem yöneticisi** (`SYS_ADMIN`; kiracı kullanıcısı değil) olarak giriş → sol menü "Lisans yönetimi" (`/license`) → "Anahtar girin" → "Anahtarı denetle" → uygula (kaynaktan doğrulandı: `POST /api/admin/license/key`, ayrıca `/preview`; **denenmedi**, anahtar yoktu). Alternatif olarak anahtarı yapılandırmaya koyan betik de var, o da **denenmedi** (`faz5/license/activate-license.sh`). Lisans portalı (`license.thingsboard.io`) Google, GitHub ya da e-postayla girişe ve "Create your account" bağlantısına sahip (giriş sayfası görüldü; ücretsiz plan sayfası giriş gerektirdiği için görülmedi). Arayüzdeki çeviri metinlerinden öğrenilenler: ücretsiz anahtar bir "Community Grant"; lisanssız modda White Labeling kullanılamıyor ("Development mode — non-production use only" metni bu); lisanssız modda sistem yöneticisinden periyodik "üretim dışı" yeniden onayı isteniyor (`setup.non-production.*`).

**1) "Talk to Your Things" arayüz adı** (`faz5/branding/`, ekran görüntüsü `ui-talk-to-your-things.jpg`)
- Çekirdek jar'a dokunmadan, taban platform'un `LOADER_PATH`'indeki `/usr/share/thingsboard/conf/public/` katmanıyla: sekme başlığı (`Talk to Your Things | Ana sayfa`) ve üç logo (kendi çizdiğimiz konuşma balonu logosu). Geri alma: `install-branding.sh --uninstall`.
- **"Powered by taban platform" künyesi dokunulmadı.** **"Development mode" filigranı kaldırılmadı:** lisanssız (`NON_PRODUCTION_USE`) çalışmanın bildirimi; gizlemek lisans mekanizmasını aşmak olur. Meşru yol: taban platform lisans portalından ücretsiz anahtar (`TB_LICENSE_SECRET`; hesap açmak kullanıcının işi). Anahtarla ücretsiz *üretim* kullanımına geçilirse `LICENSE` künyenin ve adın değişmemesini ister; o durumda katman kaldırılmalı. Hocaya sorulacak. Ayrıntı: `faz5/branding/README.md`.
- Lisanssız mod süre sınırlı: 30 gün birikimli çalışmanın ~3,5 günü kullanıldı (`tb_cluster.non_production_uptime_ms` = 304.630.347 ms, 22 Kasım).

**2) Telegram düğümü** (`faz5/telegram-node/`, sahte sunucu ve uçtan uca sınama `faz5/telegram_e2e.py`, sonuç `faz5/results/telegram-e2e.md`)
- Yeni kural düğümü `telegram` (EXTERNAL): şablonlu metni Bot API `sendMessage`'a zaman uyumsuz yollar; `Success` / `Failure`; sonuç metadata'da (`telegramStatus`, `telegramMessageId`, `telegramError`…); düğüm başına dakikalık hız sınırı; hata iletilerinden bot anahtarı çıkarılıyor. Java 11+ `HttpClient`, ek bağımlılık yok. Deploy: `extensions/telegram-node.jar`, servis yeniden başlatıldı, `component_descriptor`'a kaydoldu.
- **Birim test: 14/14** (süreç içi sahte HTTP sunucusu: başarı, 400, 429+retry_after, JSON olmayan yanıt, zaman aşımı, bağlantı reddi, 4096 karakter kırpma, anahtar sızıntısı yok, URL doğrulama, hız sınırlayıcı). `TbContext` sahteleme (Mockito) çevrimdışı yok, bu yüzden düğüm sınıfı platformda sınandı.
- **Platformda uçtan uca: 5/5** (sahte Telegram sunucusu, gerçek kural motoru): eşik altı ileti yok; eşik üstü doğru metinle gider; dakikalık sınır (5 ileti → 3 gider, 2'si fallback'e); API hatası 400 → fallback'e hata metniyle; zaman aşımı → fallback'e.
- **Gerçek Telegram'a gönderim denenmedi** (bot anahtarı gerekir; kullanıcı vermedi). Bot anahtarı kural zincirinin JSON'unda düz metin. Hız sınırı bellekte, yeniden başlayınca sıfırlanır. Düğümün arayüz formu yok (JSON editörü). Maven ile derlenmedi (çevrimdışı yol).

**3) Türkçe yerelleştirme** (`faz5/locale/`, ekran görüntüsü `ui-turkce-ana-sayfa.jpg`)
- **Eksikler:** `extract_missing.py` kurulu arayüzdeki gerçek dosyalardan çıkardı: tr_TR'de 1.666 eksik anahtar (13.493 anahtarın %87,7'si çevrilmişti): `agent` 616, `iot-hub` 235, `subscription` 130, `solution-creator` 121, `setup` 79, `widget-action` 78, … Eksik anahtarlar arayüzde İngilizce görünüyordu (sunucu Türkçe dosyayı İngilizce üstüne birleştiriyor).
- **Çeviri:** `agent` hariç **1.050 anahtar** (`tr-01…05.json`) elle çevrildi: sözlük tutarlılığı için mevcut Türkçe terimler esas alındı (Pano, Cihaz, Varlık, Kural zinciri, Kiracı, Ağ geçidi…). Çeviri yapay zekâ ile yapıldı, **anadil konuşuru tarafından gözden geçirilmedi**; ton ve terimler gözden geçirilmeli.
- **Doğrulama (`merge_tr.py`):** her çeviri anahtarı eksik listesinde var, boş çeviri yok; `{{x}}`, `{x}`, `${x}`, `$[x]`, HTML etiketleri, `&#123;` ve ICU `plural/select` değişkenleri İngilizce ile birebir aynı (hata olursa birleştirme durur). Sonuç: tr_TR kapsamı **%87,7 → %95,4** (12.919/13.493); kalan 616 anahtar `agent` bölümü.
- **Kurulum ve bir ders:** Çeviri önce statik dosya gibi sunuldu ama arayüz çeviriyi **sunucu API'sinden** (`/api/translation/full/tr_TR`) alıyor; sunucu `public/assets/locale/…json` dosyalarını başlangıçta bir kez okuyup bellekte tutuyor. Bu yüzden kurulum, taban platform'un `LOADER_PATH` katmanına (`conf/public/assets/locale/`) dosya koyup **servisi yeniden başlatmayı** gerektirdi (`install-locale.sh`). Yeniden başlatmadan sonra ana sayfa Türkçe geldi ("Çözüm şablonları", "Cihazlar ve varlıklar", "YZ çözüm oluşturucu", "İzleme", "Bildirimler").
- **Hâlâ İngilizce kalanlar:** "Getting started", "Rule engine", "Device profiles" (ana sayfadaki dokümantasyon bağlantıları: veri olarak geliyor), katalog öğe adları, "NEW" rozeti ve çevirisi zaten İngilizceyle aynı olan 271 değer (birimler, teknik terimler).
- **Sınırlama:** Katman jar'ı değiştirmiyor; taban platform'u `.deb` ile yükseltirsek (dosya adları/anahtarlar değişebilir) çeviriyi yeniden üretmek gerekir (`extract_missing.py` → `merge_tr.py`).

## 11. Açık riskler ve doğrulanmamışlar

- Hiçbir efor tahmini ölçülmedi, kabadır.
- AI sohbet ve Solution Creator'ın on-prem'de çalışıp çalışmadığı denenmedi (abonelik token'ı gerektiriyor gibi görünüyor).
- Emülatörün bağımsız kullanılabilirliği doğrulanmadı.
- `service/cf` hesaplama kodunun ayrıntılarına bakılmadı.
- Üçüncü taraf açık veri setlerinin lisansları (NAB, SKAB) doğrulanmadı.
- `thingsboard-edge` ve `thingsboard-python-client-sdk` GitHub'da lisansı "NOASSERTION" gösteriyor, kullanmadan önce kendi LICENSE dosyalarına bakılmalı.
- Maven ile gerçek `mvn clean install` yolu henüz doğrulanmadı (sunucu kapalı).
- **WSL boşta kalınca kapanıyor ve taban platform de duruyor.** 21 Kasım'da gözlendi (`wsl -l -v` durumu "Stopped", Windows'tan `localhost:8080` erişilemedi). Açık tutmak için bir WSL oturumu açık kalmalı (`wsl -d Ubuntu -u root -- sleep infinity`). Alternatif olarak `.wslconfig` içinde boşta kapanma süresi değiştirilebilir (yapılmadı).
- Faz 1 verisi sentetik ve tek cihazdan geliyor, sonuçlar gerçek veriye genellenemez.
- Canlı akışta CF çıktı kaybının nedeni doğrulanmadı ("birleştirme" yalnızca bir varsayım).
- Yeniden işlemeden sonra alarm CF'sinin yeniden tetiklenip tetiklenmediği doğrulanmadı.
- Arayüz ve REST için taban platform'un demo tenant kullanıcısı (projenin varsayılan demo hesabı) kullanıldı. Bu hesap yalnızca yerel örnek içindir.
- **Faz 2:**
  - K1 sonuçları tek koşturma ve sentetik verilerle, güven aralığı yok; gerçek veride performans bilinmiyor.
  - K1 model uyumsuzluğuna duyarlı: C'de F1 0,41; harmonik sayısını seçmek için tanı yöntemi henüz yok.
  - Isınma döneminde (ilk 360 örnek) anomaliler kaçırılıyor ve modeli bozabilir.
  - Düğüm durumu bellekte, servis yeniden başlayınca ısınma yeniden başlıyor.
  - `anomaly-node/pom.xml` Maven ile derlenmedi (taban platform'un Maven sunucusu erişilemezdi). Doğrulanmış yol `build-offline.sh`.
  - Düğüm sınıfı (`TbAnomalyDetectionNode`) için `TbContext` sahtelemeli birim test yok.
  - Cihaz sayfasında K1 cihazının "En son telemetri" ekran görüntüsü alınamadı (sekme tıklaması yanıt vermedi); değerler REST API ile doğrulandı.
  - Maven Central'dan JUnit konsol başlatıcısı indirildi (SHA-1 doğrulandı).
- **Faz 3:**
  - K1 kampüs sonuçları S1'de F1 0,44, S2'de 0,77: veriye duyarlı, tek koşturma, güven aralığı yok. Ayar 9 varyantla yalnızca S1'de seçildi (S2 ayar seçiminde kullanılmadı).
  - Veriler sentetik ve hafta sonu etkisi yok; gerçek bir kampüs verisiyle doğrulanmadı.
  - Aggregation CF'leri geçmişe dönük veriyle yalnızca `reprocess` ile çalışıyor; zamanlanmış güncelleme kapatıldı. Gerçek zamanlı akışta davranışı denenmedi.
  - Alarm tablosu widget'ının satırları ekranda doğrulanmadı; pano ekran görüntüsünde alt iki widget kısmen görünüyor.
  - `anomaly-node` hat tabanı Maven ile derlenmedi (yine çevrimdışı yol).
  - Kampüs kiti platformun yerel çözüm şablonu formatında değil.
  - Pano ve REST için demo tenant kullanıcısıyla oturum açıldı (yerel örnek).
- **Faz 4:**
  - **WSL2 sanal makinesi her ~35 sn'de ~3 sn donuyor** (duvar saati atlıyor). Gecikme sonuçlarından etkilenen bildirimler çıkarıldı ama nedeni bulunamadı; bu donma taban platform'un kendi zaman damgalarını da etkileyebilir. Kesin sayılar için gerçek bir Linux makinede tekrar gerekir.
  - Yük üreteci, taban platform ve PostgreSQL aynı makinede CPU paylaşıyor; mutlak hızlar bu makineye özgü. Üst uçta (12.800/sn) üreteç de ~3–4 çekirdek kullanıyor.
  - Ana merdiven yalnızca 20 cihazla; CF için "cihaz başına hız" bulgusu 5/20/50 cihazda yalnızca 100 ve 400 ileti/sn'de görüldü, mekanizması araştırılmadı.
  - WebSocket bildirim oranı bazı koşularda %76–%95'e düştü ve 12.800/sn'de oturum kapandı (`server.ws.max_queue_messages_per_session` = 1000). Düşüş nedeni araştırılmadı; WS yalnızca gecikme için, tamlık için REST kullanıldı.
  - Gecikme tabanının toplu yazma ayarlarından geldiği yorumu yapılandırma değiştirilerek sınanmadı; K1'in ham veriyi geç göstermesinin nedeni (5 ek satır) doğrulanmadı.
  - Gerçek Prometheus/Grafana kurulmadı; `observability/` altındaki yapılandırma ve sorgular çalıştırılmadı. Platform izleyici betik bir WSL oturumunda çalışıyor (servis olarak kurulmadı).
  - Alarm kuralları gerçek yükte hiç tetiklenmedi; yalnızca yapay değerle sınandı.
  - Her koşu tek tekrar, 30 sn; güven aralığı yok. `apt` ile iki Python paketi kuruldu (`python3-paho-mqtt`, `python3-websocket`), `thingsboard.conf` değişti (yedek `/opt/tbsrc/thingsboard.conf.faz4-oncesi`).
  - 200 `load-*` cihazı ve milyonlarca telemetri satırı veritabanında duruyor (temizlenmedi).
- **Faz 5:**
  - **Lisanssız mod 30 gün birikimli çalışmada sunucuyu kapatır** (~3,5 gün kullanıldı). Kalıcı çözüm ücretsiz lisans anahtarı; anahtar betiği (`faz5/license/activate-license.sh`) yazıldı ama anahtar olmadığı için **hiç denenmedi**. Anahtara geçince "Talk to Your Things" katmanı lisansın ücretsiz üretim kullanımı koşullarıyla (taban platform adı ve logosu görünür kalmalı) çelişebilir; hocaya/lisansa sorulmalı.
  - Telegram düğümü gerçek Telegram'la denenmedi; bot anahtarı kural zincirinde düz metin; `TbContext` sahtelemeli test yok.
  - Türkçe çeviri yapay zekâ ile yapıldı, anadil konuşuru tarafından gözden geçirilmedi; `agent` bölümü (616 anahtar) çevrilmedi (kapsam %95,4).
  - Arayüz katmanı (`conf/public/`) taban platform'un `.deb` ile yükseltilmesinde sürüme özgü dosya adlarını (`chunk-646QWT7R.js`) bozabilir; çeviri yeniden üretilmeli. Sunucu çeviriyi başlangıçta bir kez okuduğundan çeviri değişince servis yeniden başlatılmalı.
  - Telegram sınama zinciri/cihazı platformda duruyor ve sahte sunucu adresine (`127.0.0.1:8099`) bakıyor; sunucu yokken yüksek sıcaklık verirse düğüm `Failure` verir (zararsız).

## 12. Dosya ve konum envanteri

| Ne | Nerede |
|---|---|
| Çalışan taban platform | WSL `thingsboard` servisi, `http://localhost:8080` (WSL boşta kalırsa kapanabilir) |
| Yapılandırma / günlükler | WSL `/etc/thingsboard/conf/thingsboard.conf`, `/var/log/thingsboard/` |
| Ana depo analiz kopyası (salt okunur) | WSL `/opt/tbsrc/thingsboard` (`v4.4.0.2`, `adf34aa`) |
| Örnek düğümler deposu | WSL `/opt/tbsrc/rule-node-examples` (`release-4.4`, `e44434b`) |
| PoC derleme çıktısı | WSL `/opt/tbsrc/poc-build/custom-nodes-poc.jar` |
| Yüklü özel düğüm JAR'ı | WSL `/usr/share/thingsboard/extensions/custom-nodes-poc.jar` |
| Platform jar'ları (çıkarılmış) | WSL `/opt/tbsrc/tb-libs/BOOT-INF/lib/` |
| `.deb` yedeği | `C:\Users\abdul\Desktop\thingsboard-4.4.0.2.deb` |
| Notlar, betikler, çıktılar | `capstone/` klasörü (bu dosya dahil) |
| Faz 1 betikleri, veri ve sonuçlar | `capstone/faz1/` (`data/`, `results/`) |
| Faz 1 platform varlıkları | cihaz profili `capstone-anomaly`, cihaz `anomaly-sensor-01`, 2 CF (cihaz profili düzeyinde) |
| Faz 2 kodu, testler, sonuçlar | `capstone/faz2/` (`anomaly-node/`, `results/`) |
| Faz 2 veri setleri | `capstone/faz1/data_b/` (B, held-out) ve `capstone/faz1/data_c/` (C, model uyumsuzluğu) |
| Faz 2 platform varlıkları | kural zinciri `K1 anomaly chain`, cihaz profili `capstone-anomaly-k1`, cihazlar `anomaly-sensor-k1-a` ve `anomaly-sensor-k1-b` |
| Düğüm JAR'ı (yüklü) | WSL `/usr/share/thingsboard/extensions/anomaly-node.jar` (yedeği `/opt/tbsrc/k1-build/anomaly-node.jar`) |
| JUnit konsol başlatıcısı | WSL `/opt/tools-dl/junit-platform-console-standalone-6.1.3.jar` |
| Faz 3 kodu, veri, sonuçlar | `capstone/faz3/` (`data/`, `data_s2/`, `results/`, `widgets/`) |
| Faz 3 platform varlıkları | kural zinciri `Campus K1 chain`, varlıklar Kampüs/A Blok/B Blok/Yurt, 12 `campus-*` cihazı, pano "Akıllı Kampüs", widget `tenant.capstone_anomaly_timeline` |
| Faz 4 kodu ve sonuçları | `capstone/faz4/` (`loadtest.py`, `setup_load.py`, `platform_monitor.py`, `setup_monitor.py`, `report.py`, `run_*.sh`, `observability/`, `results/`) |
| Faz 4 platform varlıkları | 200 `load-*` cihazı, profiller `capstone-load-min` ve `capstone-platform-monitor`, kural zinciri `Load min chain`, cihaz `tb-platform-monitor`, 2 alarm CF'si, pano "Platform İzleme" |
| Faz 4 yapılandırma değişikliği | WSL `/etc/thingsboard/conf/thingsboard.conf` (Prometheus iki satır); yedek `/opt/tbsrc/thingsboard.conf.faz4-oncesi` |
| Yük testi anahtarları (yerel, paylaşılmaz) | `faz4/data/tokens_load.local.json`, `faz4/data/monitor_token.local`; `capstone/.gitignore` `*.local*` dosyalarını dışlıyor |
| Faz 5 kodu ve sonuçları | `capstone/faz5/` (`branding/`, `telegram-node/`, `locale/`, `license/`, `telegram_e2e.py`, `mock_telegram.py`, `results/`) |
| Telegram düğümü JAR'ı (yüklü) | WSL `/usr/share/thingsboard/extensions/telegram-node.jar` (derleme `/opt/tbsrc/telegram-build/`) |
| Arayüz katmanı (ad, logo, Türkçe çeviri) | WSL `/usr/share/thingsboard/conf/public/` (`assets/*.svg`, `chunk-646QWT7R.js(.gz)`, `assets/locale/locale.constant-tr_TR.json`); kaldırma: `branding/install-branding.sh --uninstall`, `locale/install-locale.sh --uninstall` + servisi yeniden başlat |
| Faz 5 platform varlıkları | kural zinciri `Telegram alert chain`, cihaz profili `capstone-telegram`, cihaz `telegram-demo-01` (sahte Telegram sunucusuna yönlendirilmiş sınama zinciri) |
| Çıkarılmış özgün arayüz (salt okunur) | WSL `/opt/tbsrc/ui-extract/` (jar'dan çıkarıldı; yama kaynağı ve çeviri karşılaştırması) |

> Maven ile derlenmiş gerçek JAR'ı yükleyeceğimiz gün önce PoC JAR'ı `extensions` klasöründen silmek gerekir (sınıflar çakışmasın).

## 13. Hocaya anlatım için taslak

### Bir dakikalık özet

1. taban platform 10 yıllık, yaklaşık 29 bin commit'lik bir IoT platformu (4.4'ten beri "source-available"). Sıfırdan yazmak yerine `v4.4.0.2`'yi taban alıyoruz ve çekirdekte olmayan özellikleri ekliyoruz.
2. Kaynak kodu inceleyip kanıtlı boşluklar bulduk: çekirdekte anomali tespiti ve tahmin yok (ayrı, ücretli eklentide), bildirim kanalları sınırlı, arayüzde birim test yok, Türkçe çeviri %87,7, gözlemlenebilirlik hazır değil, performans verisi eksik.
3. **Faz 0:** Çekirdek koda dokunmadan özel kural düğümü yükleyebildiğimizi kanıtladık (üç düğüm arayüzde görünüyor). Bu sırada taban platform'un kendi Maven sunucusuna bağımlılık riskini bulduk ve çevrimdışı bir derleme yolu geliştirdik.
4. **Faz 1:** Etiketli sentetik veriyle (16 anomali olayı) platformun calculated field ve TBEL özellikleriyle, kod yazmadan bir anomali tespit taban çizgisi kurduk ve ölçtük. Olayların 14/16'sı yakalandı, ama nokta bazlı F1 yalnızca 0,33, 3 sürüklenmenin 2'si kaçtı ve günde yaklaşık 6 yanlış alarm var.
5. **Faz 2:** Bu zayıflıklara karşı mevsimsellik farkındalıklı ve CUSUM'lu bir Java kural düğümü yazdık ve platforma yükledik. Aynı verilerde taban çizgisini geçiyor (A: F1 0,90 ↔ 0,33; held-out B: 0,68 ↔ 0,32). Ama mevsimsellik tek sinüs olmayınca (C) kesinlik çöküyor (F1 0,41); 2 harmonikle toparlıyor (0,92). Java kodu Python referansıyla birebir uyuşuyor (parite testi) ve platformda her mesaj için çıktı üretiyor (4.320/4.320).
6. **Faz 3:** Düğümü 12 cihazlı bir akıllı kampüs senaryosunda uçtan uca kullandık (varlık hiyerarşisi, kural zinciri, alarmlar, bina/kampüs toplamları, pano ve kendi yazdığımız özel widget). İlk ayar plato biçimli yüklerde yetersiz kaldı (F1 0,20); düğüme "hat" tabanı ekleyince geliştirme verisinde 0,44, held-out veride 0,77 oldu (K0: 0,04 ve 0,13). Platformda 6.912 mesajın hepsi için çıktı üretildi ve alarmlar K1 bayraklarıyla birebir eşleşti.
7. **Faz 4:** Yük ve gecikmeyi ölçtük (50 koşu, ~2,25 milyon ileti; MQTT yükü, WebSocket ile uçtan uca gecikme). Tek makinede kaydetme yolu 12.800 ileti/sn'ye kadar eksiksiz çalıştı, cihazdan arayüze ortanca gecikme ~130–150 ms (büyük olasılıkla veritabanı toplu yazma gecikmesinden). K1 Java düğümü 6.400 ileti/sn'ye kadar eksiksiz ve ~265 ms ortanca gecikmeyle çalıştı; K0 calculated field ise 200 ileti/sn'de bile ~0,7 sn gecikmeli ve 400/sn'de çıktıların %12'sini üretemedi. Sınırın toplam hıza değil cihaz başına hıza bağlı olduğunu ve CF kuyruğunun yoklama aralığını 1000 → 100 ms yapmanın gecikmeyi ~3 kat düşürdüğünü (verimi değiştirmeden) gösterdik. Ayrıca taban platform'un kendi Prometheus metriklerini kendi panosuna ve alarm kurallarına bağladık. Ölçümü bozan bir ortam sorunu bulduk (WSL2 sanal makinesi her ~35 sn'de ~3 sn donuyor) ve istatistikten arındırdık.
8. **Faz 5 (yan görevler):** (a) Çekirdekte olmayan Telegram bildirimi için kural düğümü yazdık (14 birim test, platformda sahte Telegram sunucusuyla 5/5 uçtan uca sınama: başarı, dakikalık sınır, API hatası, zaman aşımı, fallback ilişkisi; gerçek bota gönderim denenmedi). (b) Arayüzde Türkçe çeviri eksikti (%87,7): `agent` hariç 1.050 eksik anahtarı çevirip %95,4'e çıkardık, yer tutucu doğrulamasıyla; çekirdek jar'ı değiştirmeden bir katmanla sunuluyor. (c) Arayüz adını/logosunu "Talk to Your Things" yaptık (katman, geri alınabilir; "Powered by taban platform" künyesi duruyor). Filigran ve 30 günlük süre sınırı taban platform'un lisans mekanizması: aşmadık; ücretsiz lisans anahtarı alınınca kalkar (anahtar betiği hazır, denenmedi).
9. **Sonraki adım:** Gerçek ya da gerçeğe yakın veriyle doğrulama, günlük seviye değişimine dayanıklılık, düğüm durumunun kalıcılığı ve yapılandırma formu; ölçümlerin gerçek bir Linux makinede ve çok cihazlı (50+) yüklerle tekrarı.

### Gösterilecekler

1. `faz1/results/faz1-sonuclar.md` (sonuç tabloları).
2. Ekran görüntüleri: `faz1/results/ui-en-son-telemetri.jpg`, `faz0/ciktilar/ui-ozel-dugumler-palet-sum.jpg`, `faz0/ciktilar/ui-ozel-dugum-check-key.jpg`.
3. Canlı gösterim (WSL açık olmalı): `http://localhost:8080` → Cihazlar → `anomaly-sensor-01` → En son telemetri; Kural zincirleri → Root Rule Chain → düğüm paletinde "sum" araması.
4. Betikler: `faz1/generate_data.py` (veri üreteci) ve `faz1/evaluate.py` (ölçüm).
5. Faz 2: `faz2/results/karsilastirma-cevrimdisi.md` (A, B, C karşılaştırması), `faz2/results/e2e-platform.md` (platformda uçtan uca), `faz2/results/yanlis-alarm-analizi.md`, `faz2/results/ui-k1-kural-zinciri.jpg`.
6. Faz 2 canlı (WSL açık olmalı): Kural zincirleri → `K1 anomaly chain` (düğüm "Analitik" renginde). Düğüm kodu: `faz2/anomaly-node/` (`AnomalyDetector.java`, `TbAnomalyDetectionNode.java`, testler).
7. Faz 3: `faz3/results/ui-kampus-panosu.jpg` (pano), `faz3/results/campus-e2e.md`, `faz3/results/campus-offline-data.md` ve `campus-offline-data_s2.md`, `faz3/results/sweep-gelistirme-verisi.txt`. Canlı (WSL açık olmalı): Panolar → "Akıllı Kampüs". Özel widget: `faz3/widgets/anomaly_timeline.js`.
8. Faz 4: `faz4/results/yuk-testi-ozet.md` (başlıca sonuçlar ve tüm tablolar), `faz4/results/e1-grafik.png` (gecikme, tamlık, CPU), `faz4/results/ui-platform-izleme-ust.jpg`, `ui-platform-izleme-alt.jpg`, `ui-platform-alarmlar.jpg`, `faz4/results/platform-config.txt` (gecikmeyi açıklayan ayarlar). Canlı (WSL açık olmalı): Panolar → "Platform İzleme"; `platform_monitor.py` çalıştırılıp bir yük koşusu başlatılırsa grafikler canlı oynar (`faz4/README.md`).
9. Faz 5: `faz5/locale/ui-turkce-ana-sayfa.jpg` (Türkçe ana sayfa), `faz5/branding/ui-talk-to-your-things.jpg` (yeni ad ve logo), `faz5/results/telegram-e2e.md` (Telegram düğümü uçtan uca), `faz5/telegram-node/README.md`. Canlı (WSL açık olmalı): ana sayfa Türkçe ve "Talk to Your Things" başlığıyla; Kural zincirleri → `Telegram alert chain` (düğüm "Harici" renginde, adı `telegram`).

### Olası sorular ve cevaplar

- **Neden sıfırdan yazmadın?** taban platform'un ölçeği (yaklaşık 29 bin commit, ~57 MB kaynak) capstone süresine sığmaz, hocanın isteği de repoyu kullanarak geliştirmekti. Bu yüzden "az ama derin": çekirdekte olmayan özellikleri ekleyip ölçüyoruz.
- **Lisans engel mi?** 4.4+ BUSL 1.1. Akredite eğitim kurumunun kâr amacı gütmeyen kullanımı lisansta "Commercial Purpose" tanımının dışında, dolayısıyla 1.000 cihaza kadar ücretsiz kullanım var. "Powered by taban platform" etiketi kalıyor. Geliştirme ve test için anahtar gerekmiyor (30 gün sınırı var). Ticarileşirse 100 cihaz ve tek sunucu sınırı geçerli olur. Kaynak başlıklarındaki karma Apache/BUSL ifadesi için hocaya sorulacak.
- **Özgün katkın ne?** (1) Kanıtlı boşluk analizi, (2) tekrar üretilebilir bir anomali tespit hattı: etiketli veri üreteci, platform kurulumu, ölçüm betiği ve parite testi, (3) platform bulguları: canlı akışta CF çıktı kaybı, CF yeniden işleme (reprocessing) ile eksiksiz değerlendirme, Maven sunucusu bağımlılığı, (4) ölçüme dayanan Kademe 1 planı.
- **Neden sentetik veri?** Gerçek etiket (*ground truth*) bilindiği için başarıyı ölçebiliyoruz. Sınırlama: tek cihaz, tek sinyal. Gerçek veriye geçiş sonraki adım.
- **Sonuçlar neden düşük?** Bilerek basit bir taban çizgisi kurduk. Zayıflıklarını ölçtük (F1 0,33, sürüklenme 1/3, günde 6,1 yanlış alarm). Amaç Kademe 1'i kanıta dayanarak gerekçelendirmek.
- **Platform çıktısının doğru olduğunu nasıl biliyorsun?** Aynı algoritmayı Python'da yazıp karşılaştırdık: 4.320 örnekte en büyük fark 2,8e-13, bayraklarda 0 fark.
- **En büyük riskler?** taban platform'un Maven sunucusuna bağımlılık, WSL'in boşta kapanması, sentetik veri, K1'in model uyumsuzluğuna ve günlük seviye değişimine duyarlılığı, ölçümlerin tek makinede ve donan bir WSL2 sanal makinesinde alınmış olması. Bölüm 6, 8, 9, 10 ve 11'de.
- **Kampüs senaryosunda neden düğüme yeni bir taban eklediniz?** İlk ayar (harmonik taban) plato ve rampa biçimli yüklerde F1 0,20 verdi; yanlış alarmların büyük kısmı sabah rampasındaydı. "Hat" tabanı (parçalı doğrusal profil) bunu karşıladı: geliştirme verisinde F1 0,44. Ayarı yalnızca geliştirme verisinde seçtik (9 varyant, hepsi kayıtlı), held-out veri sonradan üretildi: F1 0,77.
- **S1 ile S2 arasındaki fark neden bu kadar büyük (0,44 ↔ 0,77)?** S1'de son günde uzun yanlış alarmlar var (günlük yük seviyesi değişimi). Tek koşturma ve güven aralığı olmadığı için sonucu "yaklaşık 0,4–0,8 aralığında, veriye duyarlı" diye yorumluyoruz.
- **Akıllı kampüs platformun çözüm şablonu mu?** Hayır: REST ile kurulan, betiklerle tekrar üretilebilen bir kit. Yerel çözüm şablonu formatı paketli (`solution.json`) ve çekirdeği değiştirmek Maven sunucusu kapalı olduğu için mümkün değildi.
- **Özel widget'ı nasıl yaptınız?** Widget editörü yerine REST ile, saf DOM/SVG içeren ~130 satırlık bir JavaScript dosyasından (derleme gerektirmez). Ölçüm, taban çizgisi ve anomali bayrağını aynı grafikte gösteriyor.
- **A'daki sonuç aşırı uyum (overfitting) değil mi?** A tasarım verisi olduğu için iyimser. B held-out: farklı tohum, gürültü, genlik ve faz; parametreler B üretilmeden önce sabitlendi ve B bir kez koşturuldu. F1 0,68'e düştü (ilk günden sonra 0,85); düşüş ısınma dönemi ve yüksek gürültüyle açıklanıyor.
- **Algoritma gerçek veride çalışır mı?** Bilmiyoruz, veriler sentetik. C veri setinde model uyumsuzluğunda (mevsimsellik tek sinüs değilken) çöktüğünü gösterdik: F1 0,41. Gerçek veriye geçiş sonraki adım.
- **Neden calculated field yerine Java düğümü?** Faz 1'de CF canlı akışta çıktıların %11'ini kaybetti. Düğüm yolunda 4.320/4.320 çıktı var. RLS ve CUSUM kalıcı durum gerektiriyor, düğümde durumu kendimiz tutuyoruz (CF'de bunun için bir yol aramadık). Ayrıca algoritma ayrı bir sınıf olduğu için birim test ve Python ile parite testi mümkün oldu.
- **Düğümü başkası kullanabilir mi?** JAR `extensions` klasörüne kopyalanır, JSON ile yapılandırılır. Arayüz formu yok. Maven derlemesi doğrulanmadı (taban platform'un Maven sunucusu kapalıydı).
- **Atıf?** taban platform'a atıf veriyoruz, BUSL şartlarına uyuyoruz, kendi kodumuzu ayrı klasörlerde tutuyoruz (`faz1/` ve sonraki fazlar).
- **Platform ne kadar yük kaldırıyor?** Bu makinede (16 mantıksal işlemci, WSL2, yük üreteci aynı makinede) sadece kaydeden yol 20 cihazdan 12.800 ileti/sn'ye kadar eksiksiz çalıştı; K1 düğümlü yol 6.400/sn'ye kadar eksiksiz ve ölçülü, 12.800/sn'de kayıt eksiksiz ama WebSocket oturumu kapandı; calculated field yolu ise 200/sn'de. Mutlak sayılar bu makineye özgü, yollar arası oranlar daha anlamlı. Tek tekrar, güven aralığı yok.
- **Gecikme nasıl ölçüldü?** Her iletinin zaman damgası, gönderildiği an. Arayüzün kullandığı WebSocket aboneliğine bildirim ulaştığı an varış. Hepsi aynı makinede olduğu için saat farkı yok. Ham veri ile türetilmiş çıktı ayrı ayrı ölçüldü; fark analizin maliyeti.
- **Neden ~100–150 ms'lik bir taban var?** Büyük olasılıkla taban platform'un SQL zaman serisi yazmaları toplu yapması (`sql.ts.batch_max_delay` = 100 ms, güncel değer tablosu için 50 ms). Yazma verimi için gecikme ödünü. Yapılandırmayı değiştirip denemedik, yani bu bir yorum.
- **K1 düğümü neden calculated field'dan çok daha hızlı?** Ölçülen: CF 200/sn'de ~0,7 sn gecikmeli, 400/sn'de çıktıların %12'si yok, 800/sn'de birikim 10 sn'ye çıkıyor; K1 düğümü 6.400/sn'de eksiksiz. Olası nedenler: CF çıktısı ayrı bir kuyruktan 1000 ms yoklamayla işleniyor ve cihaz başına çıktılar birleşiyor (cihaz başına 8/sn'de tam, 20/sn'de eksik); düğüm ise kural zincirinin içinde ileti geldiği anda çalışıyor. Birleşme mekanizmasını kaynak kodundan doğrulamadık.
- **CF'yi hızlandırmak mümkün mü?** Kısmen: yoklama aralığını 1000 → 100 ms yapınca ortanca gecikme ~0,65 sn → ~0,23 sn oldu, ama 400/sn'de eksik çıktı oranı değişmedi. Yani gecikmeyi ayar düzeltiyor, verimi değil. Bedeli: +0,1–0,2 çekirdek CPU.
- **Ölçüme güveniyor musun?** Yollar arası farklar çok büyük (örneğin CF ↔ K1 4–7 kat gecikme, 32 kat verim). Ana merdiveni iki kez koşturduk (ilk tur saat atlaması düzeltmesinden önce); CF sonuçları benzer çıktı (400/sn'de çıktı oranı %84,0 ↔ %87,6; 200/sn'de ortanca gecikme 696 ↔ 691 ms). Ama ortam kusurlu: WSL2 sanal makinesi her ~35 sn'de ~3 sn donuyor; bunu ölçerek bulduk, etkilenen bildirimleri istatistikten çıkardık ve ilk (düzeltmesiz) turu kanıt olarak sakladık. Ayrıca tek makine ve tek tekrar. Kesin sayı için gerçek bir Linux makinede tekrar gerekir.
- **Gözlemlenebilirlik için ne yaptınız?** taban platform'un Prometheus uç noktasını açtık (iki ortam değişkeni), metrikleri 5 sn'de bir okuyup kendi cihazına yazan bir izleyici ve "Platform İzleme" panosu kurduk (CPU, heap, GC, veritabanı havuzu, kural motoru verimi ve süresi). İki alarm kuralı (heap > %85, kural motoru ortalama süresi > 1 sn) kod yazmadan calculated field ile kuruldu; gerçek yük bu eşiklere ulaşmadığı için yapay değerle sınadık: alarm doğdu ve temizlendi. Gerçek Prometheus/Grafana kurmadık; yapılandırma ve sorgu örnekleri hazır ama çalıştırılmadı.
- **Neden WebSocket 12.800/sn'de kapandı?** taban platform oturum başına bekleyen güncelleme kuyruğu 1000'i aşınca oturumu `1008 Max pending updates` ile kapatıyor (`server.ws.max_queue_messages_per_session`). Bu arayüze itme kanalının bir güvenlik sınırı; kayıt etkilenmedi (REST sayımı %100). Gerçek bir panoda bir tarayıcı bu kadar güncelleme almaz.
- **taban platform "ücretsiz repo" değil mi, neden filigranı/30 gün sınırını kaldırmadınız?** Kod açık ve değiştirilebilir, ücretsiz kullanım var (akredite eğitim kurumunun kâr amacı gütmeyen kullanımı ticari sayılmıyor). Ama ücretsiz *üretim* kullanımı ücretsiz bir lisans anahtarı ister; anahtarsız çalışan örnek "Development mode" filigranı taşır ve 30 günlük birikimli çalışma süresinden sonra kapanır (`thingsboard.yml`'deki açıklama). Bu bir lisans denetimi; yamalayıp aşmak yerine ücretsiz anahtar alınması doğru yol (kredi kartı istenmiyor). Süre yalnızca sunucu çalışırken işliyor, veriler silinmez.
- **Telegram düğümünü gerçek Telegram'la denediniz mi?** Hayır: bot anahtarı yoktu. Telegram'ın yerine geçen yerel bir sahte sunucuyla sınadık (istek yolu, gövde, hata ve zaman aşımı davranışı dahil). Gerçek botla denemek için @BotFather'dan bot oluşturup anahtarı ve sohbet kimliğini düğüme girmek yeterli.
- **Türkçe çeviri güvenilir mi?** Çeviri yapay zekâ ile yapıldı, anadil konuşuru gözden geçirmedi. Yapısal olarak doğrulandı (yer tutucular, HTML etiketleri, çoğul biçimleri İngilizceyle birebir aynı) ve arayüzde göründü; ton ve terim seçimi gözden geçirilmeli. Kapsam %87,7 → %95,4; kalan %4,6 `agent` bölümü (bu projede kullanılmayan yeni özellik).
- **Arayüz adını nasıl değiştirdiniz, çekirdeği değiştirdiniz mi?** Hayır. taban platform sınıf yoluna `conf/public/` katmanı ekleniyor; oradaki dosyalar jar içindekilerin önüne geçiyor. Sekme başlığı ve logo değişti. Geri alma tek komut. "Powered by taban platform" künyesine dokunmadık.

---

## 14. 4.3'e geçiş — taban platform 4.3.1.9 (Apache 2.0), `com.ttyt` paketleri ve lisans temizliği

Yukarıdaki Bölüm 1–13, projenin ilk kurulum ve Faz 0–5 deneyleri sırasında kaydedilmiş tarihsel çalışma notlarıdır; tüm deney çıktıları (`*/results/`, `*/ciktilar/` ve ekran görüntüleri) **4.4 ölçümü** olarak olduğu gibi korunmuştur. 3 Aralık 2026 itibarıyla proje, tam açık kaynak özgürlüğü ve temiz ürün kimliği için **Apache License 2.0** lisanslı **taban platform `v4.3.1.9`** tabanına taşınmıştır:

1. **Neden 4.3 CE (Apache 2.0)?**
   - `v4.3.1.9` sürümünün tamamı Apache License 2.0 ile lisanslıdır ve güvenlik güncellemeleri **20 Temmuz 2027**'ye kadar sürmektedir.
   - 4.3 CE tabanında lisans anahtarı zorunluluğu, 30 günlük çalışma süresi sayacı veya geliştirme kipi filigranı yoktur.
   - Apache 2.0 koşulları altında (telif başlıkları ile `LICENSE`/`NOTICE` atfı korunarak ve taban platform markası ürünü tanıtmak için kullanılmayarak) ürün tamamen **Talk to Your Things** kimliğiyle sunulabilir. 4.4 kaynak kodundan hiçbir parça kopyalanmamıştır.

2. **Yedekleme ve 4.3 Kurulumu (Faz A — `ops/migrate-to-43.sh`):**
   - Kaldırma öncesinde 4.4 PostgreSQL veritabanı (`pg_dump`), yapılandırma, `conf/public`, `extensions` ve günlükler `/opt/ttyt-yedek/4.4/` altına yedeklenmiş; veritabanı yedeği boş bir veritabanına geri yüklenerek tablo ve varlık sayılarıyla (`109` tablo, `26` cihaz, `7` kural zinciri, `13` CF) doğrulanmıştır.
   - **OpenJDK 17** (`--release 17`) ve resmi `thingsboard-4.3.1.9.deb` paketi sıfır veritabanı üzerinde kurulmuş; 4.4'e özgü geliştirme kipi ve lisans anahtarı ortam değişkenleri `/etc/thingsboard/conf/thingsboard.conf` dosyasından temizlenmiş, Faz 4 Prometheus ayarları korunmuştur.
   - `v4.3.1.9` içinde `AI models` ayarı, `AI request` kural düğümü ve yerel `Ollama` sağlayıcısının mevcut olduğu doğrulanmıştır. 4.3 API'sinde `ComponentType.ANALYTICS` sabiti bulunmadığından anomali düğümü `ComponentType.TRANSFORMATION` bileşen türüne uyarlanmıştır.

3. **Paket Yeniden Adlandırma ve Lisans Temizliği (Faz B):**
   - Kendi Java kural düğümlerimiz `com.ttyt` paket öneki altına taşınmış ve `Tb` sınıf öneki kaldırılmıştır:
     - `com.ttyt.rule.analytics.AnomalyDetectionNode` (`anomaly-node.jar`, `11/11` birim test + parite)
     - `com.ttyt.rule.notification.TelegramNode` (`telegram-node.jar`, `14/14` birim test + `5/5` sahte sunucu e2e)
   - Düğümlerin taban platform eklenti tarayıcısı tarafından bulunması için `/etc/thingsboard/conf/thingsboard.conf` dosyasına `export PLUGINS_SCAN_PACKAGES=org.thingsboard.server.extensions,org.thingsboard.rule.engine,com.ttyt` eklenmiş; `build.sh`, iki `build-offline.sh`, `faz2/setup_k1_platform.py`, `faz3/setup_campus.py`, `faz3/campus_parity.py` ve `faz5/telegram_e2e.py` yeni sınıf adlarıyla güncellenmiştir (`faz0/` tarihsel PoC kanıtı olarak dokunulmadan bırakılmıştır).
   - 4.4'e özgü lisans etkinleştirme betiği kaldırılmış, `reset-sysadmin-password.sh` betiği `ops/` klasörüne taşınmıştır (`sysadmin.local` `.gitignore` kapsamındadır).
   - Kendi kodumuz için kök dizinde Apache License 2.0 [`LICENSE`](LICENSE) dosyası ve taban platform 4.3.1.9 atfını içeren [`NOTICE`](NOTICE) dosyası oluşturulmuş; [`README.md`](README.md), [`faz5/branding/README.md`](faz5/branding/README.md) ve [`PLAN-AI-PANEL.md`](PLAN-AI-PANEL.md) 4.3 CE (Apache 2.0) mimarisine göre güncellenmiştir.

## Talk to Your Things yol haritası: 4 Aralık 2026 durumu

- **Bitti:** A (4.3 geçişi, yeniden ölçüm), B (adlandırma, lisans), C (arayüz yama seti, kullanılmayan aktarımlar kapalı; giriş sonrası sayfalar `ui/check-ui.mjs` ile tarandı), D1 ("Kampüs Özeti" ana pano), D2 (`--buildings`, `--devices-per-building`; yalnızca kuru çalıştırma), E1/E2 (haftalık rapor, gizli bilgiler), F (Ollama, `ttyt-api`), G1 ("Sor"), G2 ("Ara"), G3 (`faz5/explain_chain.py`, sahte Telegram ile uçtan uca), G4 (rapor AI özeti), `make verify`, ADR 0002-0004, demo betiği (`docs/demo-5dk.md`).
- **Ölçümler:** 15 arama cümlesinde `qwen2.5:7b` 10/15 birebir süzgeç, 12/15 doğru sonuç, ortanca 5,8 sn (`ttyt-api/bench/arama-sonuclari.json`). RQ2 (48 soru): `ttyt-api/bench/rq2-sonuclar.md`.
- **Kalan:** AI aramada bulanık/gömme eşleşmesi; G3'ün alarma yorum yazması ve kampüsün K1 zincirine bağlanması; bulut modeli karşılaştırması; rapor zamanlayıcısının kurulumu (`/etc/ttyt-api.env` içine servis hesabını kullanıcı girmeli).
- **Bilinen sorunlar:** "Akıllı Kampüs" panosunda bina/kampüs gücü 0 kW (güç hesaplanmış alanlarının son değeri 0.0). `qwen2.5:7b` bazen yanıta Çince karıştırıyor (yerine ham araç verisi yazılıyor) ve bina cihaz sayısını yanlış veriyor. Alarm açıklaması veride olmayan neden uydurabiliyor.
- **Not:** `campus_parity.py` artık fark bulursa sıfırdan farklı kodla çıkar.
- **7 Aralık 2026:** Ollama Windows'ta ekran kartında (`ops/ollama.md`). "Sor" ~4 sn, "Ara" 1-3 sn; RQ2 varsayılan birleşim 43/48, ortanca 3,0 sn.
- **7 Aralık 2026 (argüman düzeltmeleri):** modelin yanlış doldurduğu araç argümanları tolere ediliyor. 48 soru 43→46, görülmemiş 15 soru 13→15 (`ttyt-api/bench/rq2-sonuclar.md`). 67 test geçti.
- **9 Aralık 2026 (model değişimi):** varsayılan model `qwen2.5:7b` yerine `gemma4:12b` (düşünme kapalı, ekran kartı). Aynı 101 soruda tek koşu: `qwen2.5:7b` 95, `qwen3:8b` 98, `qwen3.5:9b` 87, `gemma4:12b` 101; ortanca 3,3 sn. Ek 26 zor soruda 25→26 (araç şemasına `key` açıklaması eklendi). "Ara" 15 cümlede `gemma4:12b` 14/15 birebir, 15/15 sonuç, ortanca 1,8 sn (`qwen2.5:7b` 8/15, 4,9 sn). Ham yanıtlar `ttyt-api/bench/model-deneme/`. Üretim hızı ~37 token/sn; istem önbellekte, süre neredeyse yalnız üretim. `qwen2.5:7b`, `qwen3:8b`, `qwen3.5:9b` Ollama'dan silindi. Tek koşu, küçük sahte veri.
- **10 Aralık 2026 (kalanların kapatılması):**
  - **G3 tamam:** kampüs K1 zincirine "Alarm Created → K1 alarmı mı? → REST `ai explain`" dalı eklendi (`faz3/setup_campus.py`, `--chain-only`, isteğe bağlı `--telegram-chat`). K1 alarmı ALARM CF'den `ALARM_CREATED` mesajıyla (veri = alarm JSON) zincire gelir. `ttyt-api` alarmı tanır; servis hesabı varsa K1 çıktılarını (z-skor, kural, taban çizgisi; "Sor"daki `explain_anomaly_alarms` ile aynı hesap) okur, açıklamayı yazar ve alarma yorum olarak ekler (`POST /api/alarm/{id}/comment`). Açıklamada veride olmayan bir sayı geçerse açıklama atılır, Telegram açıklamasız gider. Uçtan uca sınama `faz3/g3_alarm_e2e.py`: sahte Telegram'a açıklamalı ileti 10,1 sn, alarm yorumu yazıldı (geçici demo hesabıyla; sonra kaldırıldı). Servis hesabı `/etc/ttyt-api.env` içinde boş: rapor ve alarm yorumu için kullanıcı girmeli (yorum için kiracı kullanıcısı gerekir).
  - **G2 bulanık arama tamam (varsayılan kapalı, `TTYT_SEARCH_FUZZY=1`):** bina ya da ad eşleşmezse benzerlik = max(`bge-m3` gömme kosinüsü, karakter benzerliği); bina eşleşmesi ancak en iyi aday ikinciden 0,1 öndeyse yapılır. Gömme işlemcide (`num_gpu: 0`), sohbet modeliyle ekran kartı belleği için yarışmaz. Gerçek modelle 9 cümle: "Yrut", "B blk", "a bloğu", "öğrenci yurdu", "Yurt binası" doğru binaya; "C Blok" belirsiz (eşleşme yok), "Kütüphane", "spor salonu", "yatakhane" eşleşmez. Yalnız gömme kullanılınca "C Blok" → "B Blok" 0,82 ile yanlış eşleşiyordu.
  - **Rapor zamanlayıcısı kuruldu:** `ttyt-report.timer` (Pazartesi 08:00). Rapor üretimi geçici hesapla denendi (51 alarm, 27 K1 olayı); gönderim için servis hesabı ve Telegram bilgileri gerekli.
  - **Prometheus kuruldu (WSL, Ubuntu paketi 2.45, `localhost:9090`):** taban platform hedefi `up`. 4.3 geçişinde `METRICS_ENABLED=true` düşmüştü, `ruleEngine_*` serileri yoktu; eklendi (yedek: `thingsboard.conf.metrics-oncesi`). Yapılandırma: `faz4/observability/prometheus.yml`.
  - **0 kW güç hatası:** kök neden, aggregation CF'nin `defaultValue: "0"` ile açılışta "şimdi" zamanlı sahte 0 toplam yazması; geçmiş tarihli veriden sonra en son değer 0 kalıyordu. Ayrıca 4.3'te `reprocess` ucu yok (4.4 özelliği), geçmiş toplamlar hiç hesaplanmamıştı (A Blok'ta 6 nokta). Düzeltme: `defaultValue` kaldırıldı (açılışta yazım yok; canlı akışta toplam doğru: `faz3/agg_realtime_e2e.py` 25,0 ve 35,0 kW, ~10 sn tekilleştirme). Geçmiş toplamlar `faz3/backfill_aggregates.py` ile sayaç verisinden yazıldı (her bina 576 nokta; kampüs son değeri 176,188 kW). Eski sahte 0 noktaları `--delete-stale` ile silinebilir (silinmedi, onay bekliyor).
  - **Model sorunları:** `gemma4:12b` ile 2 koşuda 254 yanıtta Çince karakter yok; envanter ve "en çok alarm" soruları doğru. Alarm açıklamasındaki uydurma neden, G3'te gerçek K1 verisi ve sayı denetimiyle sınırlandı.
  - **Düğüm testleri:** `TbContext` Mockito olmadan `java.lang.reflect.Proxy` ile sahtelendi. `AnomalyDetectionNodeTest` (4: yapılandırma hatası, eksik anahtar, çıktı anahtarları, ısınma sonrası sıçrama ve cihaz başına ayrı durum) ve `TelegramNodeTest` (4: şablon ve başarı, API hatası, dakika sınırı, yapılandırma). `build.sh`: 38/38 (15 + 23).
  - **Çeviri:** 4.3 arayüzünde kurulu Türkçe kapsam %98,8. Eksik yalnız 117 `ce-grant.*` anahtarı; bu kartı C1 yama seti kaldırdığı için ekranda görünmüyor. Notlardaki 616 `agent` anahtarı 4.4'e özgü, 4.3'te yok.
  - **D2 gerçek koşu:** `--buildings 4 --devices-per-building 5` platformda kuruldu (4 bina, her biri 5 cihaz, kampüse bağlı), sonra eklenen 8 cihaz ve C Blok silinip varsayılan 12 cihaza dönüldü.
  - **K1 güven aralığı (`faz3/seed_ci.py`, 10 tohum, olaylar kaydırılmış):** K1 F1 ortalama 0,55 (sd 0,16, %95 GA [0,43; 0,66], aralık 0,40–0,82); K0 F1 0,11 ([0,10; 0,13]). K1 duyarlılığı 0,87 [0,81; 0,93], kesinliği 0,42 [0,29; 0,55]: kayıp çoğunlukla yanlış alarmda. S2'deki 0,77 iyimser bir çekiliş; K1 her tohumda K0'dan yüksek.
  - **Hâlâ açık:** bulut modeli karşılaştırması (API anahtarı yok), gerçek Telegram botuyla deneme (bot anahtarı yok), çevirinin anadil gözden geçirmesi, gerçek Linux'ta Faz 4 tekrarı, kampüs kitinin çözüm şablonu biçimi, 200 `load-*` cihazının ve sahte 0 toplam noktalarının silinmesi (onay bekliyor). Ekran kartı belleği: makinede başka uygulamalar belleği tutunca `gemma4:12b` (tahmin 7,1–9,0 GiB, boş 7,6–8,5 GiB) Ollama tarafından boşaltılıp yeniden yükleniyor; o sırada yanıt 50 sn'ye çıkıyor.
