# anomaly detection — Talk to Your Things kural düğümü (Kademe 1)

Mevsimsellik farkındalıklı anomali tespiti yapan özel kural düğümü (`com.ttyt.rule.analytics.AnomalyDetectionNode`, ThingsBoard CE 4.3 üzerinde `TRANSFORMATION` bileşen türü). Capstone Faz 2'nin ürünü; kendi kodumuz Apache License 2.0 ile lisanslıdır.
Faz 1'deki kod yazmayan taban çizgisinin (calculated field + z-skoru) üzerine kurulur ve onunla aynı veri ve ölçüm betiğiyle karşılaştırılır.

## Algoritma (ayrıntı: `../k1_reference.py`, Java karşılığı: `AnomalyDetector.java`)

1. **Mevsimsel taban çizgisi:** özyinelemeli en küçük kareler (RLS, unutma çarpanı 0,999) ile çevrimiçi öğrenilir. İki taban seçeneği var (`seasonalBasis`):
   - `harmonic` (varsayılan): günlük periyotlu harmonik regresyon (`a + Σ b·sin + c·cos`); düzgün mevsimsellik için.
   - `hat` (Faz 3): periyodik parçalı doğrusal profil (`hatKnots` düğüm, varsayılan 24); plato/rampa biçimli, programa bağlı yükler için (ders binası, yurt gibi).
2. **Artık ve z-skoru:** artığın üstel ağırlıklı ortalaması ve varyansı ile `z = (r − ort) / σ`.
3. **Kurallar:** nokta (`|z| ≥ 4`), seri (`|z| ≥ 3` art arda 3 örnek), CUSUM (`k = 0,5`, `h = 8`), donma (son 10 örneğin std'si < 0,01).
4. **Taban çizgisi donması:** işaretlenen örneklerde model ve istatistik güncellenmez; kalıcı anomaliler süreleri boyunca işaretli kalır. 360 örnekten uzun işaretlemede öğrenme yeniden başlar.

## Çıktı

Gelen telemetri mesajından, aynı cihaz ve aynı zaman damgasıyla yeni bir telemetri mesajı üretir (`Success` ilişkisi):
`k1_zscore`, `k1_anomaly` (0/1), `k1_rule` (bit maskesi: 1 nokta, 2 seri, 4 cusum, 8 donma), `k1_baseline`, `k1_sigma`.
Anahtar bulunamazsa ya da sayısal değilse `Failure`.

## Yapılandırma

Varsayılanlar `AnomalyDetectionNodeConfiguration` içinde; arayüzde özel form olmadığı için düğüm yapılandırması JSON editöründe düzenlenir.
Önemli alanlar: `valueKey` (varsayılan `temperature`), `outputPrefix` (`k1_`), `seasonalBasis` (`harmonic` ya da `hat`), `harmonics` (1; mevsimsellik tek sinüs değilse 2), `hatKnots` (24), `warmupSamples` (360; örnekleme seyrekse düşürün, ör. 10 dk aralıkta 144).
Zaman sabitleri örnek sayısıyla verilir; örnekleme aralığı 1 dk'dan farklıysa `warmupSamples`, `maxFlagRun` ve `flatWindow` ona göre seçilmelidir (kampüs örneği: `arsiv/faz3/campus_common.py`).

## Derleme, test, kurulum

```bash
# WSL'de, root: ThingsBoard sunucusu ya da Maven gerekmez (Java 17)
# Not: /etc/thingsboard/conf/thingsboard.conf içinde PLUGINS_SCAN_PACKAGES listesine com.ttyt eklenmiş olmalıdır.
bash build-offline.sh      # derle + 11 birim test + Java↔Python parite testi + JAR
bash deploy-k1.sh          # JAR'ı extensions klasörüne kopyala, servisi yeniden başlat, kaydı doğrula
```

`pom.xml` Maven için uyarlandı ama **Maven ile derlenmedi** (ThingsBoard'un Maven sunucusu erişilemezdi). Doğrulanmış yol `build-offline.sh`.

## Sınırlamalar

- Cihaz durumu bellektedir: servis yeniden başlayınca ısınma (360 örnek) yeniden başlar.
- Düğüm mesajların zaman sırasıyla geldiğini varsayar.
- Mevsimsellik modeli günlük periyotlu harmoniklerdir; model uyumsuzsa (ör. tek harmonik yetmezse) yanlış alarm artar (bkz. `../results/yanlis-alarm-analizi.md`).
- Isınma döneminde olan anomaliler kaçırılabilir ve taban çizgisini bozabilir.
- Düğüm için platformda birim test yok (TbContext sahteleme gerektirir); algoritma ayrı sınıfta test edildi, düğüm uçtan uca platformda doğrulandı.
