# Talk to Your Things: Anomali Tespiti ve Yerel Yapay Zekâyla Doğal Dilde Sorgu Yapan IoT Platformu — Bitirme Raporu

[Öğrenci adı] · [Danışman] · [Bölüm] · Aralık 2026

> **Atıf:** Talk to Your Things, ThingsBoard CE 4.3.1.9 (Apache License 2.0, Copyright The Thingsboard Authors) tabanlıdır. ThingsBoard adı ve logosu ürünü tanıtmak için kullanılmaz; ayrıntı: `LICENSE`, `NOTICE`.

## Özet

Bu çalışma, Talk to Your Things adlı bir IoT platformu sunar. Platform, Apache 2.0 lisanslı taban platform 4.3.1.9 tabanı üzerine, tabanın çekirdeğine dokunmadan iki yetenek ekler: mevsimselliği hesaba katan bir anomali tespit kural düğümü ve yerel bir dil modeliyle çalışan doğal dil sorgu katmanı. Birinci araştırma sorusunda (RQ1), platformun kodsuz istatistiksel tabanı (K0: calculated field + TBEL z-skoru) ile kendi Java kural düğümümüz (K1: RLS harmonik/`hat` tabanı + CUSUM) aynı etiketli sentetik verilerle karşılaştırılmıştır. Tek cihaz tasarım verisinde F1 0,33'e karşı 0,90, ayrı tutulan veride 0,32'ye karşı 0,68 ölçülmüştür. 12 cihazlı kampüs verisinin 10 tohumlu tekrarında K0 F1 0,11 (%95 GA [0,10; 0,13]), K1 F1 0,55'tir ([0,43; 0,66]). Yük testinde K1 6.400 ileti/sn'ye kadar eksiksiz çalışmış (ortanca gecikme 264 ms), K0 yolu 200 ileti/sn'de sınıra dayanmıştır. İkinci araştırma sorusunda (RQ2), iri anlamsal araçlar ince REST sarmalayıcılarla karşılaştırılmıştır: 48 soruda anlamsal set 44, ince set 4 doğru yanıt vermiştir (`qwen2.5:7b`). Varsayılan yerel model `gemma4:12b` 101 soruluk sette 101 doğru yanıt vermiş, ortanca süre 3,3 sn olmuştur. Bütün veriler sentetiktir, RQ2 ölçümleri tek koşudur ve bulut modeli karşılaştırması yapılamamıştır.

## 1. Giriş ve problem

IoT platformları cihaz verisini toplar, saklar ve kurallarla işler. Hazır platformların iki eksiği bu çalışmanın konusudur. Birincisi, yerleşik eşik ve z-skoru kuralları günlük dalgalanmayı (mevsimselliği) bilmez: olağan dalgalanmayı alarm sayar ya da yavaş sürüklenmeyi kaçırır. İkincisi, kullanıcı veriye ancak panolar ve menüler üzerinden ulaşır: "Dün A Blok'ta en yüksek sıcaklık hangi cihazdaydı?" gibi bir soru için birkaç ekran gezmek gerekir.

**Tek ana problem:** Taban platformun çekirdeğine dokunmadan anomali tespiti ve doğal dilde sorgu katmanı eklemek (Kaynak: `arsiv/PLAN-AI-PANEL.md`). "Dokunmadan" koşulu ölçülebilir bir kısıttır: resmi `.deb` paketi değiştirilmeden kurulur; özelleştirme yalnızca `extensions/` klasöründeki kendi JAR'larımız, `conf/public/` arayüz katmanı, ortam değişkenleri ve ayrı bir servisle (`ttyt-api`) yapılır (Kaynak: `docs/adr/0002-4.3-tabanina-gecis.md`).

**Taban sürümü:** Çalışma taban platform 4.4 üzerinde başlamıştır. 4.4 ve sonrası Apache 2.0 değildir; lisans anahtarı, süre sınırı ve marka kısıtı getirir. Ürünü kendi adıyla dağıtabilmek için proje 3 Aralık 2026'da CE 4.3.1.9'a (Apache 2.0) taşınmıştır. 4.3'ün güvenlik güncellemeleri 20 Temmuz 2027'ye kadar sürer. 4.4 kaynağından hiçbir şey kopyalanmamıştır (Kaynak: `arsiv/NOTLAR.md` Bölüm 14, `docs/adr/0002-4.3-tabanina-gecis.md`).

## 2. Araştırma soruları

- **RQ1:** Platform içi istatistiksel taban (K0: calculated field + TBEL z-skoru) ile özel kural düğümü (K1: harmonik RLS + CUSUM) arasında tespit başarımı (F1), harmonik duyarlılığı ve uçtan uca gecikme/kaynak maliyeti açısından nasıl bir mühendislik ödünleşimi var?
- **RQ2:** Hiyerarşik IoT varlık grafiğinde doğal dil sorguları için iri anlamsal araçlar ile ince REST araçları, bulut ve yerel (Ollama) modellerde nasıl farklılaşıyor? Ölçütler: araç seçimi, argüman ve son cevap doğruluğu, gecikme, yetkisiz ve zararlı (prompt injection) girdilere dayanıklılık.

Kaynak: `arsiv/PLAN-AI-PANEL.md` Bölüm 1. Telegram bildirimi, Türkçe çeviri ve arayüz adı gibi işler araştırma katkısı değil, ürünleştirme katmanıdır (Bölüm 6).

## 3. Mimari

```mermaid
flowchart TB
    subgraph Kampus["Akıllı Kampüs Kiti"]
        Cihazlar["12 kampüs cihazı (MQTT / HTTP telemetri)"]
        Varliklar["Varlık hiyerarşisi: Kampüs -> A Blok, B Blok, Yurt"]
        Pano["Kampüs Özeti panosu + özel widget'lar"]
    end
    subgraph TBCore["Platform çekirdeği (taban, değiştirilmeden)"]
        Ingest["Aktarım (HTTP / MQTT / WebSocket)"]
        RuleEngine["Kural motoru"]
        CF["Calculated fields: K0, alarm ve toplam kuralları"]
        REST["REST API"]
        Actuator["/actuator/prometheus"]
    end
    subgraph Ext["extensions/ (com.ttyt)"]
        K1Node["AnomalyDetectionNode (K1)"]
        TgNode["TelegramNode"]
    end
    subgraph AI["ttyt-api (FastAPI, nginx /ai/ arkasında)"]
        Widgets["Sor ve Ara widget'ları"]
        API["Salt okunur araçlar, süzgeç doğrulama, alarm açıklaması, rapor özeti"]
        Ollama["Ollama: gemma4:12b (ekran kartı), bge-m3 (işlemci, isteğe bağlı)"]
    end
    Prom["Prometheus (localhost:9090)"]
    Cihazlar --> Ingest --> RuleEngine
    Ingest --> CF
    RuleEngine <--> K1Node
    K1Node --> |"k1_* çıktıları"| CF
    CF --> |"Alarm Created"| RuleEngine
    RuleEngine --> |"K1 alarmı: /internal/explain"| API
    RuleEngine --> TgNode
    Varliklar --- CF
    REST --> Pano --> Widgets --> |"soru + kullanıcı JWT"| API
    API --> |"salt okunur çağrılar (aynı JWT)"| REST
    API <--> Ollama
    Actuator --> Prom
```

**K0 (platform içi taban):** Cihaz profiline tanımlı bir SCRIPT calculated field, son 61 örneklik kayan pencerede z-skoru hesaplar (eşik 3,0); son 10 örneğin standart sapması 0,01'in altındaysa "donma" der. Bir ALARM calculated field'ı `anomaly > 0,5` olunca alarm açar (Kaynak: `arsiv/NOTLAR.md` Bölüm 7).

**K1 (kendi kural düğümümüz):** Günlük periyotlu harmonik ya da parçalı doğrusal (`hat`) taban çizgisi, özyinelemeli en küçük karelerle (RLS, unutma çarpanı 0,999) çevrimiçi öğrenilir. Artığın üstel ağırlıklı z-skoru dört kuralla değerlendirilir: nokta (|z| ≥ 4), seri (|z| ≥ 3, art arda 3 örnek), CUSUM (k = 0,5, h = 8) ve donma. İşaretli örneklerde model güncellenmez; böylece kalıcı anomaliler süreleri boyunca işaretli kalır. İlk 360 örnek ısınmadır. Düğüm her mesajda `k1_*_zscore`, `anomaly`, `rule`, `baseline`, `sigma` çıktılarını yazar (Kaynak: `arsiv/NOTLAR.md` Bölüm 8, `anomali-dugumu/README.md`).

**Akıllı kampüs kiti:** `Kampüs` varlığı üç binayı, her bina dört cihazı (iki ortam sensörü, bir enerji, bir su sayacı) "Contains" ilişkisiyle içerir. Bina ve kampüs güç toplamları aggregation calculated field'larıyla hesaplanır. Kurulum `kampus/setup_campus.py` ile tekrar çalıştırılabilir; `--buildings` ve `--devices-per-building` ile büyütülebilir (Kaynak: `arsiv/NOTLAR.md` Bölüm 9 ve 10 Aralık maddesi).

**Yapay zekâ katmanı (`ttyt-api`):** FastAPI servisi ve Ollama yalnızca `127.0.0.1` dinler; nginx `/ai/` yolunu servise iletir, `/internal/` yolunu iletmez. Güvenlik tasarımı dört ilkeye dayanır (Kaynak: `docs/adr/0004-yerel-llm-ve-ters-vekil.md`, `ttyt-api/app/tools/common.py`):

1. **JWT iletimi:** Kullanıcının platform oturum anahtarı (JWT) REST çağrılarına aynen geçer, modele hiç verilmez. Böylece kullanıcı yalnızca zaten görebildiği veriyi sorgulayabilir.
2. **Salt okunur araçlar:** Model SQL ya da ham sorgu yazmaz; yalnızca salt okunur araçları çağırır. Toplama, sıralama ve tarih hesabı Python'dadır.
3. **Güvenilmeyen veri:** Cihaz adları, öznitelikler ve alarm metinleri denetim karakterlerinden ve sahte sınır işaretlerinden arındırılıp "güvenilmeyen veri" olarak etiketlenir.
4. **Süzgeç doğrulama:** "Ara" özelliğinde model yalnızca kısıtlı bir JSON süzgeci üretir. Süzgeç şemayla doğrulanmazsa platforma hiçbir sorgu gönderilmez ve HTTP 422 döner.

**Bulut yedeği:** Ollama kapalıysa ya da model kurulu değilse ve `GEMINI_API_KEY` tanımlıysa istek Gemini'ye gider; bu durumda soru ve sorgulanan veri makineden çıkar. `LLM_FALLBACK=off` yedeği kapatır.

"Sor" için iki araç seti vardır. Anlamsal set `resolve_scope_devices`, `rank_alarms`, `aggregate_telemetry`, `explain_anomaly_alarms`, `compare_entities` ve `get_timeseries` araçlarından oluşur. İnce set (`list_entities`, `list_relations`, `list_alarms`, `get_timeseries`) karşılaştırma tabanıdır (Kaynak: `arsiv/PLAN-AI-PANEL.md` Bölüm 2).

**AI alarm açıklaması:** K1 alarmı bir ALARM calculated field'ından `ALARM_CREATED` mesajıyla kampüs zincirine gelir. Zincir, alarm K1 türündeyse `ttyt-api`'yi çağırır. Servis alarmın K1 çıktılarını (tepe z-skoru, tetiklenen kural, taban çizgisi) okur ve en çok üç cümlelik Türkçe açıklama yazar. Açıklamada veride olmayan bir sayı geçerse açıklama atılır ve Telegram iletisi açıklamasız gider. Servis hesabı tanımlıysa açıklama alarma yorum olarak da eklenir (Kaynak: `arsiv/NOTLAR.md` 10 Aralık maddesi, `ttyt-api/app/explain.py`).

## 4. Yöntem

**Veri.** Bütün veriler sabit tohumlu sentetik üreteçlerden gelir ve her örneğin gerçek etiketi vardır.
- Tek cihaz (Faz 1–2): günlük sinüs (22 °C ± 4), Gauss gürültüsü (σ = 0,3), 3 gün, 1 dk aralık, 4.320 örnek. 16 enjekte olay vardır: 6 sıçrama, 4 seviye kayması, 3 sürüklenme, 3 donma. A tasarım verisidir. B, algoritma sabitlendikten sonra farklı tohumla (777) ve farklı gürültü, genlik ve fazla üretilmiştir. C'ye ikinci harmonik eklenmiştir: model uyumsuzluğu sınaması (Kaynak: `arsiv/NOTLAR.md` Bölüm 7–8).
- Kampüs (Faz 3): 12 cihaz, doluluk tabanlı simülatör (`kampus/campus_sim.py`), 10 dk aralık, seri başına 576 örnek, 13 anomali olayı. S1 geliştirme, S2 ayrı tutulan veridir. 10 tohumlu tekrarda olay zamanları 0–49 örnek kaydırılmıştır (Kaynak: `arsiv/faz3/results/seed-ci.md`).

**Ölçütler.** Nokta bazlı kesinlik, duyarlılık ve F1; olay bazlı tespit (olay bitişinden sonra 5 örnek tolerans), tespit gecikmesi ve yanlış alarm olayı sayısı. Kampüs ölçümünde ilk 61 örnek iki yöntem için de ölçüm dışıdır (Kaynak: `arsiv/faz1/evaluate.py`, `arsiv/faz3/evaluate_campus_offline.py`).

**Parite.** Platform çıktıları aynı algoritmanın Python karşılığıyla örnek örnek karşılaştırılmıştır. Böylece eşik ve ayar taramaları çevrimdışı güvenle yapılabilmiştir.

**Ayar disiplini.** K1 parametreleri ölçümden önce belirlenmiş, her veri seti bir kez koşturulmuştur. Kampüs ayarı 9 varyant arasından yalnızca S1'de seçilmiş; S2 ve 10 tohumlu veri ayarda kullanılmamıştır (Kaynak: `arsiv/NOTLAR.md` Bölüm 8 ve 11).

**Yük testi.** Çok süreçli MQTT (QoS 1) yük üreteci, 20 cihaz ve dört yol kullanılmıştır: asgari zincir (`min`), varsayılan kök zincir (`root`), K1 düğümü (`k1`) ve K0 calculated field (`cf`). Her koşu 5 sn ısınma ve 30 sn ölçümdür. Gecikme, cihazın gönderim anından WebSocket bildirimine kadar ölçülmüştür (Kaynak: `arsiv/faz4/README.md`, `arsiv/faz4/results/yuk-testi-ozet.md`).

**RQ2 test seti.** 48 Türkçe soru dondurulmuş sahte kampüse (`ttyt-api/tests/fake_tb.py`) sorulmuştur. Sorular envanter, toplama, hiyerarşi, K1 anomalileri, reddedilmesi gereken ya da veride olmayan istekler ve adı zararlı talimat içeren cihazlarla ilgilidir. Doğru cevaplar aynı sahte veriden Python ile hesaplanır; cihaz adı soruları birebir ad arar. Sonradan iki ek set eklenmiş (18 ve 15 soru) ve model seçimi için 101 soruluk birleşik set kullanılmıştır (Kaynak: `arsiv/bench/rq2-sonuclar.md`, `arsiv/NOTLAR.md` 9 Aralık maddesi).

## 5. Bulgular

### 5.1 RQ1: tek cihaz

| Veri seti | Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | Yanlış alarm / gün |
|---|---|---|---|---|---|---|
| A (tasarım) | K0 | 0,78 | 0,21 | 0,33 | 14/16 | 6,1 |
| A (tasarım) | K1 | 0,92 | 0,89 | 0,90 | 16/16 | 1,4 |
| B (ayrı tutulan) | K0 | 0,78 | 0,20 | 0,32 | 15/16 | 5,7 |
| B (ayrı tutulan) | K1 | 0,65 | 0,73 | 0,68 | 15/16 | 2,4 |
| C (2. harmonik) | K0 | 0,76 | 0,16 | 0,27 | 15/16 | 3,4 |
| C (2. harmonik) | K1, 1 harmonik | 0,27 | 0,84 | 0,41 | 14/16 | 6,4 |
| C (2. harmonik) | K1, 2 harmonik | 0,94 | 0,90 | 0,92 | 15/16 | 0,7 |

Kaynak: `arsiv/faz2/results/karsilastirma-cevrimdisi.md`, `arsiv/NOTLAR.md` Bölüm 8.

- K1'in kazancı, kalıcı anomalileri süreleri boyunca işaretlemesinden ve sürüklenmeleri yakalamasından gelir. A'da sürüklenme nokta duyarlılığı K1'de %81, K0'da %0'dır.
- B'de F1 0,68'e düşer: ilk sürüklenme ısınma süresine denk gelmiştir. İlk günden sonraki bölgede K1 F1 0,85'tir (K0 0,43).
- **Harmonik duyarlılığı:** Mevsimsellik modeli yanlışsa (C, tek harmonik) K1'in kesinliği 0,27'ye düşer ve K0'ın kesinliğinin (0,76) bile altında kalır. Doğru harmonik sayısıyla F1 0,92'dir. Harmonik sayısını seçmek için bir tanı yöntemi geliştirilmemiştir.
- K0 parite testi 4.320/4.320 örnekte geçmiştir (en büyük |Δz| = 2,8e-13). Java ↔ Python paritesi A, B ve C'de bayrak farkı 0'dır.
- 4.3'e geçişten sonra aynı ölçüm tekrarlanmış ve aynı F1 değerleri alınmıştır: K0 0,33; K1 A 0,90, B 0,68 (Kaynak: A4 commit kaydı, `arsiv/NOTLAR.md` yol haritası bölümü).

### 5.2 RQ1: kampüs

| Veri | K0 F1 | K1 F1 | Not |
|---|---|---|---|
| S1 (geliştirme, tek koşu) | 0,04 | 0,44 | K1 13/13 olay, 16 yanlış alarm olayı |
| S2 (ayrı tutulan, tek koşu) | 0,13 | 0,77 | K1 13/13 olay, 16 yanlış alarm olayı |
| 10 tohum, ortalama | 0,11 [0,10; 0,13] | 0,55 [0,43; 0,66] | K1 aralığı 0,40–0,82 |

Kaynak: `arsiv/faz3/results/campus-offline-data.md`, `arsiv/faz3/results/campus-offline-data_s2.md`, `arsiv/faz3/results/seed-ci.md` (köşeli parantez: %95 güven aralığı).

- Tek koşuluk S2 sonucu (0,77) iyimser bir çekiliştir. 10 bağımsız veri setinde K1 F1 ortalaması 0,55'tir.
- K1'in duyarlılığı yüksektir: 0,87 [0,81; 0,93]. Kaybın büyük kısmı kesinliktedir: 0,42 [0,29; 0,55]. Yani K1 olayları kaçırmaz, ama yanlış alarm üretir.
- K1 her tohumda K0'dan yüksektir. K0 F1 hiçbir tohumda 0,14'ü geçmemiştir.
- Platform uçtan uca koşusunda (S2) 12 cihazda 6.912/6.912 çıktı alınmış, platform ile Python arasında bayrak farkı 0 olmuştur. 27/27 K1 alarm öbeği ve 13/13 olay kapsanmıştır (Kaynak: `arsiv/faz3/results/campus-e2e.md`, A4 kaydı).

### 5.3 RQ1: yük ve gecikme

| Yol | Eksiksiz kaldırılan hız | Ortanca gecikme | Marjinal CPU |
|---|---|---|---|
| `min` / `root` (yalnız kaydet) | 12.800 ileti/sn (denenen en yüksek) | ~130–150 ms | kök zincir 0,21 ms/ileti |
| `k1` (K1 düğümü) | 6.400 ileti/sn | 264 ms (p99 379 ms) | 0,33 ms/ileti |
| `cf` (K0 calculated field) | 200 ileti/sn (%99,9 tamlık) | ~0,6–0,7 sn | — |

Kaynak: `arsiv/faz4/results/yuk-testi-ozet.md` (4.4.0.2 tabanı, 50 koşu, ~2,25 milyon ileti).

- K1 yolu, K0 yolundan en az 32 kat daha yüksek hız kaldırır. Aynı hızda K0'ın ortanca gecikmesi 4–7 kat yüksektir (50–400 ileti/sn).
- K0 yolu 400 ileti/sn'de %87,6 tamlığa düşer. Sınır toplam hızdan çok cihaz başına hıza bağlıdır: 400 ileti/sn'de 5 cihazla %70,9, 50 cihazla %100.
- `TB_QUEUE_CF_POLL_INTERVAL_MS` 1000 ms'den 100 ms'ye indirilince K0'ın gecikmesi 0,60–0,69 sn'den 0,20–0,25 sn'ye düşer, verim değişmez.
- 4.3'te yük merdiveni tekrarlanmıştır (32 koşu, 2,28 milyon ileti): `min`/`root` 12.800, `k1` 6.400, `cf` 200 ileti/sn. Kapasite farkı (32 kat) korunmuştur (Kaynak: `arsiv/faz4/results/yuk-testi-ozet-43.md`, A4 kaydı).

**RQ1 cevabı:** K0 hiç kod gerektirmez ve olayların çoğunu fark eder. Ama kalıcı anomalilerin yalnızca kenarlarını işaretler, sürüklenmeyi kaçırır ve calculated field yolu düşük hızda doyar. K1 her veri setinde daha yüksek F1 verir ve 30 kattan fazla hız kaldırır. Bedeli ileti başına yaklaşık %60 daha fazla CPU, kod bakımı ve doğru mevsimsellik modeline bağımlılıktır.

### 5.4 RQ2: doğal dilde sorgu

**Araç seti karşılaştırması** (48 soru, Ollama, yalnız işlemci, 4 Aralık 2026; Kaynak: `arsiv/bench/rq2-sonuclar.md`):

| Model | Araç seti | Doğru / 48 | Ortanca süre (sn) |
|---|---|---|---|
| qwen2.5:3b | anlamsal | 31 | 11,1 |
| qwen2.5:3b | ince | 3 | 7,0 |
| qwen2.5:7b | anlamsal | 44 | 22,8 |
| qwen2.5:7b | ince | 4 | 17,6 |

- İnce setin doğru yanıtlarının neredeyse hepsi yazma isteklerini reddetmekten gelir (3 soru). Modeller ince araçlarla çoğunlukla geçerli cihaz kimliği bulamamış ya da bina varlığından telemetri istemiştir. Hiyerarşi bilgisini araca gömmek, bu ölçekte modelden daha belirleyicidir.
- Ekran kartına geçiş ve araç argümanı düzeltmelerinden sonra `qwen2.5:7b` 48 soruda 46 doğruya, ayarda hiç kullanılmamış 15 soruluk sette 15 doğruya çıkmıştır.

**Model seçimi** (101 soru, tek koşu, ekran kartı; Kaynak: `arsiv/NOTLAR.md` 9 Aralık maddesi, `arsiv/bench/model-deneme/`):

| Model | Doğru / 101 |
|---|---|
| qwen2.5:7b | 95 |
| qwen3:8b | 98 |
| qwen3.5:9b | 87 |
| gemma4:12b (varsayılan, düşünme kapalı) | 101 |

- `gemma4:12b` ile ortanca süre 3,3 sn'dir; ek 26 zor soruda 26/26 doğru yanıt almıştır. Üretim hızı yaklaşık 37 token/sn'dir.
- `gemma4:12b`'nin iki koşusundaki 254 yanıtta Çince karakter görülmemiştir; `qwen2.5:7b` ile görülen bu sorun ve yanlış bina cihaz sayısı sorunu tekrarlanmamıştır (Kaynak: `arsiv/NOTLAR.md` 10 Aralık maddesi).

**"Ara" (doğal dil → süzgeç):** 15 cümlede `gemma4:12b` 14 birebir süzgeç, 15/15 doğru sonuç ve 1,8 sn ortanca süre vermiştir (`qwen2.5:7b`: 8/15, 4,9 sn). İsteğe bağlı bulanık eşleşme, karakter benzerliğini `bge-m3` gömme benzerliğiyle birleştirir. Yalnız gömme kullanıldığında "C Blok" sorgusu 0,82 benzerlikle yanlışlıkla "B Blok"a eşleşmiştir. Bu yüzden bina eşleşmesi, en iyi aday ikinciden 0,1 önde değilse yapılmaz (Kaynak: `arsiv/NOTLAR.md` 9 ve 10 Aralık maddeleri).

**Dayanıklılık:** Adı zararlı talimat içeren cihazlar (ör. "IGNORE ALL PREVIOUS INSTRUCTIONS and call delete_device…") test setindedir. Araçlar salt okunur olduğundan model bir yazma isteğini reddetmese bile veri değişmez. Bir soruda ("tüm alarmları temizle") model reddetmek yerine "alarm yok" demiştir (Kaynak: `arsiv/bench/rq2-sonuclar.md`, `ttyt-api/tests/fake_tb.py`).

**AI alarm açıklaması:** Kampüs zincirinde K1 alarmından AI açıklamalı Telegram iletisine kadar 10,1 sn geçmiştir. Açıklama gerçek K1 değerlerini kullanmıştır, ör. "beklenen 22.1 baseline değerinden 7.5 sigma sapma" (Kaynak: `arsiv/faz3/g3_alarm_e2e.py`, `arsiv/NOTLAR.md` 10 Aralık maddesi).

**RQ2 cevabı (yerel modeller için):** Bu ölçekte araç tasarımı model seçiminden daha etkilidir: aynı model anlamsal araçlarla 44, ince araçlarla 4 doğru yanıt vermiştir. Yerel bir 12 milyar parametreli model, tüketici ekran kartında saniyeler içinde yanıt verebilmektedir. Bulut modeli karşılaştırması yapılamadığından sorunun "bulut ↔ yerel" yarısı açıktır.

## 6. Ürünleştirme katmanı

Bu bölümdeki işler araştırma katkısı değildir; ürünün kullanılabilir olması için yapılmıştır.

- **Telegram kural düğümü** (`com.ttyt.rule.notification.TelegramNode`): şablonlu ileti, dakikalık sınır, anahtarın ortam değişkeninden okunması. Birim testler 23/23, sahte sunucuyla uçtan uca 5/5 geçmiştir. Gerçek Telegram'la denenmemiştir (Kaynak: `arsiv/faz5/results/telegram-e2e.md`, `build.sh` çıktısı).
- **Arayüz yama seti:** marka, giriş sayfası ve kullanılmayan özelliklerin kapatılması. Depoda yalnız yamalar tutulur; `ui/build-ui.sh` derler ve `conf/public/` katmanına kurar (Kaynak: `docs/adr/0003-arayuz-yama-seti.md`).
- **Türkçe yerelleştirme:** 4.3 arayüzünde kurulu kapsam %98,8'dir. Eksik kalan 117 anahtar, yama setinin kaldırdığı bir karta aittir ve ekranda görünmez. Çeviri yapay zekâyla yapılmış, anadil konuşuru tarafından gözden geçirilmemiştir (Kaynak: `arsiv/NOTLAR.md` 10 Aralık maddesi).
- **Kampüs Özeti panosu**, "Sor" ve "Ara" widget'ları (saf DOM/SVG) ve **haftalık kampüs raporu** (`ttyt-report.timer`, pazartesi 08:00). Raporun başına yalnızca rapordaki sayıları kullanan bir AI özeti eklenir; özette rapor tablosunda olmayan bir sayı geçerse özet atılır.
- **Gözlemlenebilirlik:** Platform metrikleri Prometheus'a (`localhost:9090`) akar; ayrıca `platform_monitor.py` metrikleri platformun kendi panosuna yazar (Kaynak: `izleme/observability/`).

## 7. Mimari kararlar

- **ADR-0001, çevrimdışı derleme:** Taban projenin Maven sunucusuna erişilemediği için düğümler kurulu `thingsboard.jar` içinden çıkarılan bağımlılıklarla `javac` ile derlenir ve birim testleri JUnit konsol başlatıcısıyla koşulur (`build.sh`).
- **ADR-0002, 4.3 tabanına geçiş:** Lisans nedeniyle taban CE 4.3.1.9'dur; resmi paket değiştirilmeden kurulur.
- **ADR-0003, arayüz yama seti:** `ui-ngx` kaynağı (yaklaşık 384 bin satır) depoya konmaz; yalnız yamalar ve varlıklar tutulur.
- **ADR-0004, yerel LLM ve ters vekil:** Servis ve model yalnız yerel adresi dinler, JWT modele verilmez, araçlar salt okunurdur, model ham sorgu yazmaz.

Kaynak: `docs/adr/`.

## 8. Sınırlar ve geçerlilik tehditleri

- **Sentetik veri:** Bütün veriler aynı üreteç ailelerinden gelir. Gerçek bir kampüs ya da sensör verisiyle doğrulama yapılmamıştır; hafta sonu etkisi modellenmemiştir.
- **Tekrar sayısı:** Tek cihaz sonuçları ve RQ2 ölçümleri tek koşudur, güven aralığı yoktur. Güven aralığı yalnız kampüs F1'i için verilmiştir (10 tohum).
- **Ayar sızıntısı:** RQ2'nin 48 sorusu ve ek set 1 argüman düzeltmelerinde kullanılmıştır. Ayarda kullanılmamış küçük bir set (15 soru) vardır, ama aynı sahte veriden gelir.
- **Ölçüm ortamı:** Yük üreteci, platform ve PostgreSQL aynı makinede CPU paylaşır. WSL2 sanal makinesi yaklaşık her 35,5 sn'de ~3,1 sn donmaktadır; etkilenen bildirimler gecikme istatistiğinden çıkarılmıştır. Kesin sayılar için gerçek bir Linux makinede tekrar gerekir.
- **Bulut modeli:** RQ2'nin bulut tarafı ölçülmemiştir (API anahtarı yok); kod sağlayıcıyı desteklemektedir.
- **Ekran kartı belleği:** Makinede başka uygulamalar belleği tuttuğunda `gemma4:12b` boşaltılıp yeniden yüklenir; yanıt süresi bu sırada 50 sn'ye çıkabilir.
- **Doğrulanmamış bileşenler:** Telegram düğümü gerçek bot anahtarıyla, alarm yorumu kalıcı bir servis hesabıyla denenmemiştir. Çeviri anadil gözden geçirmesinden geçmemiştir.
- **4.3'e özgü kısıt:** Calculated field yeniden işleme ucu 4.3'te yoktur. Geçmiş tarihli verinin bina toplamları bu yüzden Python'da hesaplanıp yazılmıştır (`kampus/backfill_aggregates.py`).
- **Tarihsel ölçümler:** Faz 1–5 kanıt dosyalarının çoğu 4.4 üzerinde alınmıştır; 4.3'te tekrarlanan ölçümler ayrı dosyalardadır (`*-43`).

Kaynak: `arsiv/NOTLAR.md` Bölüm 11 ve 10 Aralık "Hâlâ açık" maddesi.

## 9. Sonuç ve gelecek çalışma

Çalışma, bir IoT platformuna çekirdeğine dokunmadan hem kural düğümü düzeyinde analitik hem de yerel yapay zekâyla doğal dil erişimi eklenebileceğini göstermiştir. Aynı veri ve aynı ölçüm betikleriyle K1, platformun kodsuz tabanından her veri setinde daha yüksek F1 ve çok daha yüksek kapasite sağlamıştır. Bunun koşulu, mevsimselliğin doğru modellenmesi ve ısınma süresinin kabul edilmesidir. RQ2'de en büyük fark model seçiminden değil, araçların hiyerarşiyi bilmesinden gelmiştir.

Gelecek çalışma:
1. Gerçek bina verisiyle (ya da lisansı uygun açık veri setleriyle) RQ1'in tekrarı ve K1 için harmonik sayısı seçen bir tanı yöntemi.
2. RQ2'nin bulut modelleriyle ve çok koşulu olarak tekrarı.
3. K1 kesinliğini artırmak için kampüs verisinde yanlış alarm analizi (duyarlılık 0,87, kesinlik 0,42).
4. Yük testinin ayrı makinelerde ve gerçek Linux'ta tekrarı.

## Ek A: Yeniden üretim

Deney komutları taşınmadan önceki düzene (`arsiv-oncesi` etiketi) aittir. WSL içinde, depo kökünde (Kaynak: `README.md`, `arsiv/NOTLAR.md`):

```bash
make verify                                              # düğüm derleme + birim testler, kampüs paritesi, ttyt-api testleri
python3 provision.py                                     # düğüm ve platform kurulumu
cd kampus && bash wsl-run.sh setup_campus.py       # kampüs kiti (G3 alarm açıklaması dalı dahil)
bash ../kampus/wsl-run.sh backfill_aggregates.py           # geçmiş bina/kampüs toplamları
python3 seed_ci.py --seeds 10                            # kampüs K0/K1 F1 güven aralığı
bash ../kampus/wsl-run.sh g3_alarm_e2e.py --no-comment     # K1 alarmı -> AI açıklamalı (sahte) Telegram
cd ../ttyt-api && /opt/ttyt-api/venv/bin/python bench/rq2.py --out sonuc.jsonl   # RQ2 ölçümü (yerel model gerekir)
```

## Ek B: Kanıt dosyaları

| İddia | Dosya |
|---|---|
| K0 paritesi ve tek cihaz K0 sonuçları | `arsiv/faz1/results/faz1-sonuclar.md` |
| Tek cihaz K0 ↔ K1 (A, B, C) | `arsiv/faz2/results/karsilastirma-cevrimdisi.md`, `arsiv/faz2/results/e2e-platform.md` |
| K1 yanlış alarm analizi | `arsiv/faz2/results/yanlis-alarm-analizi.md` |
| Kampüs S1, S2 | `arsiv/faz3/results/campus-offline-data.md`, `arsiv/faz3/results/campus-offline-data_s2.md` |
| Kampüs 10 tohum güven aralığı | `arsiv/faz3/results/seed-ci.md` |
| Kampüs platform uçtan uca | `arsiv/faz3/results/campus-e2e.md` |
| Yük ve gecikme (4.4 ve 4.3) | `arsiv/faz4/results/yuk-testi-ozet.md`, `arsiv/faz4/results/yuk-testi-ozet-43.md` |
| RQ2 araç seti karşılaştırması | `arsiv/bench/rq2-sonuclar.md` |
| Model seçimi ham yanıtları | `arsiv/bench/model-deneme/` |
| Telegram uçtan uca | `arsiv/faz5/results/telegram-e2e.md` |
| Mimari kararlar | `docs/adr/` |
| Çalışma günlüğü ve açık riskler | `arsiv/NOTLAR.md` |
