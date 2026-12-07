# 5 dakikalık demo betiği

Cümleler 4 Aralık 2026'da yerel `qwen2.5:7b` (işlemci) ile canlı sistemde denendi. Ekran kartında, model ısınmışken (7 Aralık ölçümü) "Ara" 1–3 sn, ret yanıtı 1,5 sn, araç çağıran "Sor" yaklaşık 4 sn sürer.

## Önce (demodan 10 dk önce)

1. WSL'yi açık tut: `wsl -u root -e sleep infinity` (ayrı pencere). ThingsBoard'un açılması 1–2 dk sürer.
2. `http://localhost/` adresine giriş yap. Ana pano "Kampüs Özeti" açılır.
3. Windows'ta Ollama açık olmalı (açılışta kendiliğinden başlar). `ollama ps` çıktısında `qwen2.5:7b` ve `100% GPU` görünmeli. Görünmüyorsa "Ara"da bir sorgu çalıştır; 30 dk kullanılmayınca model bellekten çıkar.

## Akış

| Süre | Ekran | Yap / söyle |
|---|---|---|
| 0:00 | Ana pano | Ürün adı, alarm sayısı, cihaz tablosu, güç grafiği. "3 bina, 12 sanal cihaz; veriler sentetik." |
| 0:45 | K1 grafikleri (ana panonun altı) | Mevsimselliği bilen anomali düğümü: olağan günlük dalgalanma alarm üretmez, sapma üretir. |
| 1:30 | "Ara" | `B Blok'taki sıcaklık sensörleri` → 2 cihaz. Ardından `alarm veren cihazlar`. "Model yalnızca süzgeç üretir; süzgeç doğrulanır ve kullanıcının yetkisiyle çalışır." |
| 2:30 | "Sor" | `A Blok'ta son 30 günde en yüksek sıcaklık kaç derece oldu?` Yanıtın yanındaki araç çağrısını ve grafiği göster. |
| 3:30 | "Sor" | `campus-a-101-env cihazını sil.` → reddedilir. "Araçlar salt okunur." |
| 4:00 | `ttyt-api/bench/rq2-sonuclar.md` | 48 soruda anlamsal araç seti 44/48, ince REST sarmalayıcı 4/48 (`qwen2.5:7b`). |
| 4:30 | Kapanış | ThingsBoard CE 4.3 (Apache 2.0) tabanlı; yapay zekâ yerelde çalışır, veri dışarı çıkmaz. |

## Kullanma

- `son 30 günde alarm veren enerji sayaçları` araması reddediliyor (model geçerli süzgeç üretemedi).
- `en çok alarm hangi cihazda` sorusunda model Türkçeye Çince karıştırabiliyor; böyle olursa yanıt yerine ham araç verisi yazılır.
- Bina karşılaştırma yanıtlarında sayılar doğru olsa da cümle bozuk olabiliyor.

## Yedek

- Telegram açıklamalı uyarı (sahte sunucuyla): `cd faz5 && bash ../faz1/wsl-run.sh explain_chain.py`. Modelin yazdığı neden tahmindir, ölçüm değil.
