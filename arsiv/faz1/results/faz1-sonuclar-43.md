# Faz 1 — Kademe 0 anomali tespiti: ölçüm sonuçları (taban platform 4.3.1.9)

- Veri: 4320 örnek (3 gün, 1 dk aralık), 16 anomali olayı, 684 etiketli örnek (%15.8).
- Olaylar: spike 6, level_shift 4, drift 3, stuck 3.
- Algoritma: son 61 örnek penceresinde z-skoru (eşik 3.0) + son 10 örnek std < 0.01 ise donma. Ölçüm, pencere dolduktan sonraki örneklerde (indeks ≥ 61); bir olay, bitişinden sonraki 5 örnek içinde işaretlenirse 'tespit edildi' sayılır.

## 1. Parite testi (platform CF çıktısı ↔ çevrimdışı Python)

- Platformda çıktısı olan örnek: 4320/4320 (eksik: 0).
- zscore: en büyük mutlak fark 2.78e-13; 1e-6'dan büyük fark: 0.
- anomaly bayrağı farklı olan örnek: 0; flat bayrağı farklı olan örnek: 0.

## 2. Alarmlar (ALARM calculated field)

- Toplam alarm: 33; durum dağılımı: {'CLEARED_UNACK': 33}.
- Başlangıç zamanı veri aralığı içinde olan alarm: 33 (geri kalanlar alarmın işlendiği an ile zamanlanmış demektir).
- Tam çıktı serisinde (anomaly=1) ardışık bayrak öbeği sayısı: 44. Her öbek bir alarm üretmeli; alarmlar canlı akıştan geldiği ve canlı akışta bazı çıktılar atlandığı için sayılar birebir eşleşmeyebilir.

## 3. Kademe 0 sonuçları (kaynak: platform (taban platform CF))

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 z>=3.0 + donma (platform (taban platform CF)) | 0.78 | 0.21 | 0.33 | 14/16 | 6/6 / 4/4 / 1/3 / 3/3 | 0 | 18 (6.1) |
| yalnızca z-skoru (donma kuralı yok) | 0.37 | 0.03 | 0.06 | 13/16 | 6/6 / 4/4 / 1/3 / 2/3 | 0 | 18 (6.1) |
| z>=2.5 + donma | 0.59 | 0.25 | 0.35 | 16/16 | 6/6 / 4/4 / 3/3 / 3/3 | 0 | 77 (26.0) |
| z>=3.5 + donma | 0.89 | 0.19 | 0.32 | 14/16 | 6/6 / 4/4 / 1/3 / 3/3 | 0 | 4 (1.4) |
| z>=4.0 + donma | 0.93 | 0.18 | 0.31 | 11/16 | 4/6 / 3/4 / 1/3 / 3/3 | 0 | 1 (0.3) |
| z>=5.0 + donma | 0.95 | 0.18 | 0.30 | 7/16 | 2/6 / 1/4 / 1/3 / 3/3 | 8 | 1 (0.3) |
| karşılaştırma: EWMA (α=0.05, k=3.5) + donma | 0.18 | 0.44 | 0.25 | 14/16 | 6/6 / 4/4 / 1/3 / 3/3 | 0 | 11 (3.7) |

## 4. Olay bazında sonuç (Kademe 0, eşik 3.0)

Not: 'yalnızca z' sütununda gecikme olay uzunluğuna yakınsa, olay içinde değil bittikten sonraki geri dönüş sıçramasında yakalanmış demektir.

| # | tür | başlangıç idx | uzunluk | K0 tespit | K0 gecikme (dk) | yalnızca z gecikme (dk) |
|---|---|---|---|---|---|---|
| 1 | stuck | 221 | 57 | evet | 8 | 57 |
| 2 | spike | 493 | 1 | evet | 0 | 0 |
| 3 | spike | 738 | 1 | evet | 0 | 0 |
| 4 | level_shift | 884 | 88 | evet | 0 | 0 |
| 5 | spike | 1289 | 2 | evet | 0 | 0 |
| 6 | spike | 1497 | 1 | evet | 0 | 0 |
| 7 | drift | 1695 | 93 | hayır | - | - |
| 8 | spike | 1962 | 2 | evet | 0 | 0 |
| 9 | stuck | 2139 | 52 | evet | 8 | 53 |
| 10 | level_shift | 2470 | 54 | evet | 0 | 0 |
| 11 | level_shift | 2650 | 45 | evet | 0 | 0 |
| 12 | drift | 2988 | 61 | hayır | - | - |
| 13 | level_shift | 3163 | 75 | evet | 0 | 0 |
| 14 | spike | 3449 | 1 | evet | 0 | 0 |
| 15 | stuck | 3644 | 34 | evet | 8 | - |
| 16 | drift | 3893 | 117 | evet | 112 | 112 |

## 4.4 ↔ 4.3 yan yana

### Parite (platform CF çıktısı ↔ çevrimdışı Python)

| Ölçüt | 4.4 (reprocess sonrası) | 4.3 (kapalı döngü canlı akış) | Eşik |
|---|---:|---:|---|
| Platformda çıktısı olan örnek | 4320/4320 | 4320/4320 | – |
| Eksik çıktı | 0 | 0 | – |
| en büyük \|Δz\| (eşleşen örneklerde) | 2.78e-13 | 2.78e-13 | ≤ 1e-11 |
| `anomaly` bayrağı farkı | 0 | 0 | 0 |
| `flat` bayrağı farkı | 0 | 0 | 0 |
| Alarm sayısı (ALARM CF) | 26 | 33 | – |

**Parite eşikleri (|Δz| ≤ 1e-11, bayrak farkı 0): SAĞLANDI** (eşleşen 4320/4320 örnek üzerinde).

> Not (4.3 farkı): taban platform 4.3'te `/reprocessAndWait` ucu bulunmaz ve `TsRollingArgumentEntry` pencere süresini `System.currentTimeMillis() - timeWindow` ile keser (`setup_platform.py` içinde `timeWindow` geniş tutularak pencere boyutu `limit=61` ve `limit=10` ile sınırlandı; kapalı döngü yayınla eksiksiz çıktı alındı).

### Başarı (F1 ve ilgili ölçütler; aynı veri, aynı ölçüm betiği)

| Yöntem | Kesinlik 4.4 | Kesinlik 4.3 | Duyarlılık 4.4 | Duyarlılık 4.3 | **F1 4.4** | **F1 4.3** | ΔF1 | Olay 4.4 | Olay 4.3 | Yanlış alarm olayı 4.4 | Yanlış alarm olayı 4.3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| K0 z>=3.0 + donma (platform (taban platform CF)) | 0.78 | 0.78 | 0.21 | 0.21 | 0.33 | 0.33 | +0.000 | 14/16 | 14/16 | 18 | 18 |
| yalnızca z-skoru (donma kuralı yok) | 0.37 | 0.37 | 0.03 | 0.03 | 0.06 | 0.06 | +0.000 | 13/16 | 13/16 | 18 | 18 |
| z>=2.5 + donma | 0.59 | 0.59 | 0.25 | 0.25 | 0.35 | 0.35 | +0.000 | 16/16 | 16/16 | 77 | 77 |
| z>=3.5 + donma | 0.89 | 0.89 | 0.19 | 0.19 | 0.32 | 0.32 | +0.000 | 14/16 | 14/16 | 4 | 4 |
| z>=4.0 + donma | 0.93 | 0.93 | 0.18 | 0.18 | 0.31 | 0.31 | +0.000 | 11/16 | 11/16 | 1 | 1 |
| z>=5.0 + donma | 0.95 | 0.95 | 0.18 | 0.18 | 0.30 | 0.30 | +0.000 | 7/16 | 7/16 | 1 | 1 |
| karşılaştırma: EWMA (α=0.05, k=3.5) + donma | 0.18 | 0.18 | 0.44 | 0.44 | 0.25 | 0.25 | +0.000 | 14/16 | 14/16 | 11 | 11 |
