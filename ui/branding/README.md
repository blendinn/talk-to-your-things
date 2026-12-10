# "Talk to Your Things" arayüz adı ve logosu

![ekran görüntüsü](ui-talk-to-your-things.jpg)

**Ne değişti:** tarayıcı sekmesindeki uygulama adı (`Talk to Your Things | Ana sayfa`) ve üç logo dosyası (kenar çubuğu, koyu zemin, daraltılmış simge).
Logo, bu projenin kendi basit çizimi (konuşma balonu + metin); TTYT logosu kullanılmadı.

**Nasıl çalışıyor:** TTYT, `LOADER_PATH=/usr/share/thingsboard/conf,...` ile `conf` klasörünü sınıf yoluna ekliyor. Oraya konan `public/` katmanı,
jar içindeki arayüz dosyalarının önüne geçiyor (denendi). Çekirdek jar'a ve TTYT kaynağına dokunulmadı.
Sekme başlığındaki ad, arayüz paketindeki varsayılan `appTitle` değerinden geliyor; Faz 5 sırasında 4.4.0.2 arayüz paketindeki `chunk-646QWT7R.js` içindeki iki yer değiştirilerek doğrulandı (dosya adı sürüme özgüdür; betik sürüm farklıysa hata verip durur). taban platform 4.3 tabanında kalıcı arayüz markalaması `ui/build-ui.sh` yama setiyle (Faz C1) üretilir; buradaki `install-branding.sh` betiği ve SVG logolar yedek (fallback) katman ve görsel kaynak olarak korunmaktadır.

```bash
bash install-branding.sh               # kur (WSL, root); tarayıcıda Ctrl+F5
bash install-branding.sh --uninstall   # geri al
```

## Lisans ve Atıf (taban platform 4.3 — Apache License 2.0)

Proje Apache License 2.0 lisanslı **taban platform 4.3** (`v4.3.1.9`) tabanına taşınmıştır:

- **Lisans anahtarı ve süre sınırı yoktur:** 4.3 CE tabanında geliştirme kipi filigranı, 30 günlük çalışma sayacı veya lisans anahtarı zorunluluğu bulunmaz.
- **Marka ayrımı:** Apache License 2.0 (Madde 6) uyarınca taban platform adı ve logosu ürünü tanıtmak için kullanılmaz; kullanıcıya görünen ürün adı **Talk to Your Things** ve logolar kendi çizimimizdir.
- **Yasal atıf:** Ürünün taban platform 4.3 (Apache 2.0) tabanlı olduğu kök [`README.md`](../../README.md), [`LICENSE`](../../LICENSE), [`NOTICE`](../../NOTICE) dosyalarında ve arayüzdeki "Hakkında" ekranında açıkça belirtilir; yamalanan kaynak dosyalarda telif başlığı korunur ve "Talk to Your Things için değiştirildi" notu eklenir.

*(Bu not bilgilendirme amaçlıdır, hukuki tavsiye niteliği taşımaz.)*
