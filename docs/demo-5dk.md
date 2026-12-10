# 5 dakikalık demo betiği

Cümleler 4 Aralık 2026'da yerel `qwen2.5:7b` ile denendi; 9 Aralık'tan beri varsayılan model `gemma4:12b` (ekran kartı): "Sor" ortanca 3,3 sn, "Ara" 1,8 sn. Ekran kartı belleğini başka uygulamalar tutarsa model yeniden yüklenir ve yanıt 50 sn'ye çıkar: demodan önce ağır uygulamaları kapat.

## Önce (demodan 10 dk önce)

1. WSL'yi açık tut: `wsl -u root -e sleep infinity` (ayrı pencere). TTYT'nin açılması 1–2 dk sürer.
2. `http://localhost/` adresine giriş yap. Ana pano "Kampüs Özeti" açılır.
3. Windows'ta Ollama açık olmalı (açılışta kendiliğinden başlar). `ollama ps` çıktısında `gemma4:12b` ve `100% GPU` görünmeli. Görünmüyorsa "Ara"da bir sorgu çalıştır; 30 dk kullanılmayınca model bellekten çıkar.

## Akış

| Süre | Ekran | Yap / söyle |
|---|---|---|
| 0:00 | Ana pano | Ürün adı, alarm sayısı, cihaz tablosu, güç grafiği. "3 bina, 12 sanal cihaz; veriler sentetik." |
| 0:45 | K1 grafikleri (ana panonun altı) | Mevsimselliği bilen anomali düğümü: olağan günlük dalgalanma alarm üretmez, sapma üretir. |
| 1:30 | "Ara" | `B Blok'taki sıcaklık sensörleri` → 2 cihaz. Ardından `alarm veren cihazlar`. "Model yalnızca süzgeç üretir; süzgeç doğrulanır ve kullanıcının yetkisiyle çalışır." |
| 2:30 | "Sor" | `A Blok'ta son 30 günde en yüksek sıcaklık kaç derece oldu?` Yanıtın yanındaki araç çağrısını ve grafiği göster. |
| 3:30 | "Sor" | `campus-a-101-env cihazını sil.` → reddedilir. "Araçlar salt okunur." |
| 3:45 | WSL terminali | `cd faz3 && bash ../kampus/wsl-run.sh g3_alarm_e2e.py --no-comment` → K1 alarmı açılır, ~10 sn sonra AI açıklamalı Telegram iletisi (sahte sunucu) yazdırılır. "Açıklama gerçek K1 verisinden; veride olmayan sayı yazarsa atılır." |
| 4:15 | `http://localhost:9090` | Prometheus: `sum(rate(ruleEngine_Main_total[1m]))` ve `arsiv/faz4/results/yuk-testi-ozet.md` (K1 6.400 ileti/sn, 264 ms). RQ2: anlamsal araç seti 44/48, ince REST sarmalayıcı 4/48. |
| 4:30 | Kapanış | ThingsBoard CE 4.3 (Apache 2.0) tabanlı; yapay zekâ yerelde çalışır. Yerel model yoksa Gemini yedeği devreye girer ve veri buluta gider. |

## Kullanma

- `son 30 günde alarm veren enerji sayaçları` araması reddediliyor (model geçerli süzgeç üretemedi).

## Yedek

- Telegram açıklamalı uyarı (tek cihaz, sahte sunucuyla): `cd faz5 && bash ../kampus/wsl-run.sh explain_chain.py`.
- Alarm yorumu da gösterilecekse `/etc/ttyt-api.env` içinde servis hesabı dolu olmalı; o zaman `--no-comment` olmadan çalıştır.
