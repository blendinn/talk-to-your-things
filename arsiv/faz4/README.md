# Faz 4 — Yük, gecikme ve gözlemlenebilirlik

Amaç: "Akıllı Kampüs" gibi bir uygulamanın altındaki platformun **ne kadar yük kaldırdığını**, **verinin uçtan uca ne kadar
sürede arayüze ulaştığını** ve **kendi sağlığını nasıl izlediğini** ölçmek; üç analiz yolunu (kaydet / K1 düğümü / K0
calculated field) aynı koşullarda karşılaştırmak. Sonuçlar ve yorum: `results/` ve `../NOTLAR.md` (Bölüm 10).

## Dosyalar

| Dosya | Görev |
|---|---|
| `setup_load.py` | Dört yol için profil/kural zinciri ve her yola 50 cihaz kurar (`data/ids_load.json`, anahtarlar yerel dosyada) |
| `loadtest.py` | Tek koşu: MQTT ile açık döngülü yük + WebSocket ile gecikme + REST ile tamlık + /proc ve Prometheus ile kaynak ölçümü |
| `run_e1.sh`, `run_e2.sh`, `run_e3.sh`, `run_all.sh` | Deney 1: dört yol × hız merdiveni (20 cihaz); Deney 2: cihaz sayısı (5 ve 50); Deney 3: CF yoklama aralığı 1000 → 100 ms (servisi yeniden başlatır, ayarı geri alır); hepsi sırayla |
| `report.py` | `results/runs.jsonl` → tablo (Markdown) ve grafik (PNG) |
| `platform_monitor.py`, `setup_monitor.py` | taban platform'un Prometheus metriklerini kendi cihazına yazan izleyici; pano ve alarm kurulumu |
| `test_alarms.py` | Alarm kurallarını yapay değerle sınar (eşik üstü → alarm, normal → temizlendi) |
| `results/yuk-testi-ozet.md` | Başlıca sonuçlar ve tüm tablolar; `runs.jsonl` ham veri |
| `results/saat-atlamasi/` | WSL2 duvar saati atlamasının kanıtı (örnekleyici betikler ve çıktıları) |
| `results/ilk-deneme/` | Saat atlaması düzeltmesinden önceki ilk tur (p99'larda yapay ~3,4 sn tepeler); kanıt olarak saklandı |
| `dump_config.sh` | Sonuçları açıklayan platform ayarlarını döker (`results/platform-config.txt`) |
| `observability/` | Gerçek Prometheus için örnek yapılandırma ve PromQL sorguları (çalıştırılmadı) |

## Yollar (aynı veri, aynı MQTT girişi; fark yalnızca platformdaki yol)

| Kod | Yol |
|---|---|
| `min` | Asgari kural zinciri: Message Type Switch → Save Timeseries |
| `root` | Varsayılan profil ve kök kural zinciri (kutudan çıktığı gibi) |
| `k1` | K1 zinciri: kaydet → anomaly detection düğümü (Java) → ikinci kaydet |
| `cf` | Kök zincir + K0 calculated field (TBEL, koda dokunmadan) |

## Ölçüm yöntemi (kısaca)

- **Gecikme:** her iletinin zaman damgası = gönderim anı (ms). WebSocket aboneliğine bildirim ulaştığında `varış − damga`.
  Yük üreteci, taban platform ve tarayıcı simülasyonu aynı makinede (aynı saat) olduğu için saat farkı yok. Ham anahtar
  (`temperature`) ve türetilmiş anahtar (`k1_zscore` / `zscore`) ayrı ayrı ölçülür; aradaki fark analizin maliyetidir.
- **Tamlık:** pencerede gönderilen ileti sayısı ↔ REST ile `agg=NONE` sayılan satırlar (kalıcılık) ve WS bildirimleri (arayüze itme).
  `COUNT` toplulaştırması **kullanılmadı**: TBEL'in `0.0` değerini tam sayı yazması yüzünden aynı anahtarda tür karıştığında yanlış sayıyor.
- **Açık döngü:** gönderim takvimi sunucu yavaşlasa da sabit (sunucu yavaşlayınca yükü kendiliğinden azaltmaz). Üretecin takvimden
  sapması ve çekirdek kullanımı raporlanır; üreteç doyarsa koşu `generator_limited` işaretlenir.
- **Kaynak:** taban platform JVM, PostgreSQL ve üreteç CPU'su `/proc`'tan, heap/GC Prometheus'tan. Hepsi **aynı makinede** (16 mantıksal
  işlemci, WSL2): CPU paylaşımı vardır, gerçek bir kurulumdaki ayrı makinelerin yerini tutmaz.
- **"Kaldırdı" tanımı:** ham ve türetilmiş kayıt ≥ %99, türetilmiş p95 ≤ 1 sn, son iletiden sonra birikim ≤ 10 sn.
- Her koşu: 5 sn ısınma + 30 sn ölçüm; koşu başında TB sakinleşene kadar beklenir; koşu sonunda sonuçların oturması beklenir.

## Çalıştırma (WSL, root)

```bash
bash ../faz1/wsl-run.sh setup_load.py --devices 50
bash run_e1.sh > results/e1.log 2>&1
python3 report.py --label ana --title "Deney 1" --out results/e1-tablo.md --png results/e1-grafik.png
```
