# Capstone Çerçevesi ve AI Sorgu Paneli Planı

Kaynak: Claude ile Gemini (Gemini 4 Carbon High) arasında iki turluk tartışma, 2 Aralık 2026. Haftalık süreler iki modelin tahminidir, ölçülmedi. Bu plan için henüz kod yazılmadı.

## 1. Capstone çerçevesi

- **Tek ana problem:** taban platform çekirdeğine dokunmadan anomali tespiti ve doğal dilde sorgu katmanı eklemek.
- **RQ1:** Platform içi istatistiksel taban (K0: calculated field + TBEL z-skor) ile özel kural düğümü (K1: harmonik RLS + CUSUM) arasında, tespit başarımı (F1), harmonik duyarlılığı ve uçtan uca gecikme/kaynak maliyeti açısından nasıl bir mühendislik ödünleşimi var? (Faz 1–4 bu soruyu büyük ölçüde cevaplıyor.)
- **RQ2:** Hiyerarşik IoT varlık grafiğinde doğal dil sorguları için iri anlamsal araçlar ile ince REST araçları, bulut ve yerel (Ollama) modellerde nasıl farklılaşıyor? Ölçütler: araç seçimi, argüman ve son cevap doğruluğu, p50/p95 gecikme, maliyet, yetkisiz ve zararlı (prompt injection) girdilere dayanıklılık.
- Faz 5 (Telegram, Türkçe çeviri, arayüz adı) araştırma katkısı olarak değil, **ürünleştirme katmanı** olarak sunulur.
- **Rapor:** mimari karar kayıtları (ADR) + deneysel değerlendirme. IEEE biçimi yalnızca kısa özet makale eki.
- **Özellik dondurma:** AI panelinden sonra yeni özellik eklenmez.

## 2. AI sorgu paneli mimarisi

- **Arayüz:** Panoya gömülen "Sor" widget'ı, `faz3/widgets/anomaly_timeline.js` ile aynı yöntem (REST ile yüklenen saf DOM/SVG). Cevap, çağrılan araçların listesi ve küçük bir grafik gösterir.
- **Servis:** Küçük bir FastAPI servisi (ters vekil arkasında). Kullanıcının taban platform JWT'sini olduğu gibi salt okunur REST uçlarına iletir; kiracı/müşteri yetkileri korunur, JWT modele gösterilmez.
- **Model SQL yazmaz**, yalnızca salt okunur araç çağırır. Toplama ve sıralamayı Python yapar.
- **Ana araç seti:**
  - `resolve_scope_devices`
  - `rank_alarms`
  - `aggregate_telemetry`
  - `explain_anomaly_alarms` (K1'in ürettiği alarm ayrıntılarını okur)
  - `compare_entities`
  - `get_timeseries` (en fazla 60 nokta ya da zorunlu `agg`)
- **Karşılaştırma (ablasyon) için ince araç seti:** `list_entities`, `list_relations`, `list_alarms`, `get_timeseries`. RQ2'nin tabanı budur (regex tabanlı ayrıştırıcı taban olarak kullanılmaz: soruları yazan kişinin yazdığı kurallar ya bilerek zayıf kalır ya da soruları ezberler).
- **Zaman:** "Dün" gibi ifadeler `Europe/Istanbul` saat dilimine göre çözülür.
- **Güvenlik:** Cihaz adları, öznitelikler ve alarm metinleri güvenilmeyen veri olarak etiketlenir.
- **Yerel model gerekçesi:** kurumsal veri egemenliği ve dış ağa kapalı tesis (OT) ağı. KVKK değil: bina telemetrisi kişisel veri değil.

## 3. Test seti (benchmark)

- ~48 soru; doğru cevaplar sentetik kampüs verisinden Python ile deterministik hesaplanır.
- İçerik: basit sorular; bina–cihaz hiyerarşisi gerektirenler; K1 anomalileriyle ilgili olanlar; reddedilmesi gereken ya da veride olmayan (en az 8 negatif); adı zararlı talimat içeren 3 cihaz.
- Araç seçimi, argümanlar ve son cevap ayrı puanlanır.
- Bulut ve Ollama deneylerinde kaynak çakışması izole edilir (WSL2'de taban platform + PostgreSQL + Ollama aynı anda bellek darboğazı yaratabilir).

## 4. Altı haftalık plan

1. `git init`, `.gitignore` (önce), kök README, `LICENSE`/`NOTICE` ve mimari harita; `faz0..faz5` olduğu yerde kalır. taban platform 4.3 (Apache 2.0) tabanı üzerinde `thingsboard.jar`'dan bağımlılık çıkarıp birim testleri de koşan `build.sh` (`com.ttyt` paket öneki; gerekçesi ADR'de: upstream Maven sunucusu erişilemez). `provision.py`. taban platform'un yerleşik AI özelliklerinin (`AI models`, `AI request` düğümü, Ollama sağlayıcısı) incelemesi ve kısıt tablosu.
2. FastAPI servisi, JWT iletimi, saat dilimi çözümü, prompt injection koruması, iki araç seti.
3. "Sor" widget'ı ve test seti.
4. Deneyler: 2 araç seti × bulut/yerel model. `make verify` (derleme + parite/birim testleri + benchmark). Özellik dondurma.
5. `NOTLAR.md`'yi bitirme raporuna dönüştürme (mimari şema, ADR'ler, RQ1–RQ2 bulguları, Faz 5 ürünleştirme ayrımı).
6. Yeni `provision.py` ortamında 5 dakikalık demo: kampüs akışı → K1 anomalisi → Telegram uyarısı → "Sor" ile kök neden sorgusu → Prometheus gecikme kanıtı. Önbellekli yedek demo ve poster.

## 5. Reddedilen öneriler

- **Klasörleri tek depo yapısına taşımak ve çevrimdışı Maven'a geçmek:** notlardaki yolları ve betikleri kırar; taban platform'un Maven sunucusu kapalı ve 4 artifact Maven Central'da yok.
- **"Tek komutla tam kurulum":** WSL2 + `.deb` + PostgreSQL'i tek komuta indirmek fazla emek. Yerine `make verify` + `provision.py`.
