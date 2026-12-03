# Faz 3 — Kampüs: platformda uçtan uca ölçüm — veri seti `data_s2` (ThingsBoard CE 4.3.1.9)

Düğüm: `anomaly detection` (hat tabanı, {'seasonalBasis': 'hat', 'hatKnots': 24, 'warmupSamples': 144, 'maxFlagRun': 144, 'flatWindow': 6}), kural zinciri `Campus K1 chain`, veri klasörü `data_s2`. 12 cihaza 4 günlük veri ~60 mesaj/sn ile (4 iş parçacığı) örnek başına bir mesaj olarak gönderildi.

## 1. Tamlık ve parite

- K1 çıktısı: 6912/6912 örnek (eksik 0); izlenen seri sayısı 12.
- Platform ↔ Python: en büyük |Δz| = 0.00e+00; `anomaly` bayrağı farklı örnek: 0.

## 2. Başarı (etiketli olaylara karşı; ilk 61 örnek ölçüm dışı)

### tüm seriler

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru, çevrimdışı) | 0.09 | 0.21 | 0.13 | 11/13 | 5/6 / 3/4 / 2/2 / 1/1 | 0 | 77 (1.8) |
| K1 (platform düğümü) | 0.69 | 0.89 | 0.77 | 13/13 | 6/6 / 4/4 / 2/2 / 1/1 | 0 | 16 (0.4) |

### yalnızca temperature

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru, çevrimdışı) | 0.10 | 0.20 | 0.13 | 5/5 | 2/2 / 1/1 / 1/1 / 1/1 | 0 | 36 (1.6) |
| K1 (platform düğümü) | 0.68 | 0.86 | 0.76 | 5/5 | 2/2 / 1/1 / 1/1 / 1/1 | 0 | 3 (0.1) |

### yalnızca power_kw

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru, çevrimdışı) | 0.08 | 0.28 | 0.13 | 2/4 | 1/2 / 0/1 / 1/1 / 0/0 | 40 | 20 (1.8) |
| K1 (platform düğümü) | 0.59 | 0.86 | 0.70 | 4/4 | 2/2 / 1/1 / 1/1 / 0/0 | 0 | 6 (0.5) |

### yalnızca flow_lpm

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru, çevrimdışı) | 0.09 | 0.17 | 0.12 | 4/4 | 2/2 / 2/2 / 0/0 / 0/0 | 0 | 21 (1.9) |
| K1 (platform düğümü) | 0.75 | 0.92 | 0.83 | 4/4 | 2/2 / 2/2 / 0/0 / 0/0 | 0 | 7 (0.6) |

## 3. Alarmlar (ALARM calculated field, K1 çıktısından)

- Toplam alarm: 51; türe göre: {'High CO2': 24, 'Temperature anomaly (K1)': 7, 'Power anomaly (K1)': 9, 'Water flow anomaly (K1)': 11}.
- K1 bayrak öbeği sayısı (ölçüm bölgesinde): 27; K1 alarm sayısı: 27; alarmı bulunan öbek: 27/27 (alarm başlangıcı = öbeğin ilk örneği).
- Olayı kapsayan bir öbek için alarm üretilen olay: **13/13**; alarm başlangıcı doğrudan olay aralığında olan olay: 13/13 (fark: olay, daha önce başlamış bir yanlış alarm öbeğinin içinde kaldı).

| # | cihaz | anahtar | tür | alarm başlangıcı olay aralığında | olayı kapsayan öbek için alarm | öbek olaydan kaç dk önce başladı |
|---|---|---|---|---|---|---|
| 1 | campus-a-101-env | temperature | drift | 1 | evet | - |
| 2 | campus-a-201-env | temperature | stuck | 1 | evet | - |
| 3 | campus-b-101-env | temperature | level_shift | 1 | evet | - |
| 4 | campus-yurt-101-env | temperature | spike | 1 | evet | - |
| 5 | campus-yurt-101-env | temperature | spike | 1 | evet | - |
| 6 | campus-a-energy | power_kw | spike | 1 | evet | - |
| 7 | campus-a-energy | power_kw | level_shift | 1 | evet | - |
| 8 | campus-b-energy | power_kw | drift | 1 | evet | - |
| 9 | campus-yurt-energy | power_kw | spike | 1 | evet | - |
| 10 | campus-a-water | flow_lpm | level_shift | 1 | evet | - |
| 11 | campus-b-water | flow_lpm | spike | 1 | evet | - |
| 12 | campus-b-water | flow_lpm | spike | 1 | evet | - |
| 13 | campus-yurt-water | flow_lpm | level_shift | 1 | evet | - |

## 4. Toplam calculated field'lar (reprocessing sonrası)

- Bina gücü (`building_power_kw`) ↔ binanın enerji sayacı gücü: en büyük göreli fark 8.17e-05 (her binada tek enerji sayacı var). Bina başına çıktı sayısı: A Blok=1, B Blok=1, Yurt=1.
- Kampüs gücü (`campus_power_kw`) çıktı sayısı: 1.
- Kampüs gücü ↔ üç bina gücünün toplamı: karşılaştırılan zaman damgası 1, en büyük mutlak fark 0.000 kW.

## 4.4 ↔ 4.3 yan yana

### A) Held-out veri seti `data_s2` (Görev A4 ana ölçümü: 4.3 platform E2E ↔ 4.4 S2 referans)

> Not: 4.4'te `data_s2` yalnızca çevrimdışı referansla ölçülmüştü (`campus-offline-data_s2.md`; K1 düğümü 4.4'te `|Δz|=0` parite gösterdiği için 4.4 S2 F1 değerleri birebir aynıdır). 4.3'te `data_s2` doğrudan platform üzerinde 12 cihaza uçtan uca koşuldu.

| 4.3 Platform Ölçütü (`data_s2`) | Değer | Eşik |
|---|---:|---|
| K1 çıktısı (tamlık) | 6912/6912 | 6912/6912 |
| en büyük \|Δz\| (platform ↔ Python) | 0.00e+00 | ≤ 1e-11 |
| `anomaly` bayrağı farkı | 0 | 0 |
| K1 bayrak öbeği ↔ alarmı olan öbek | 27 ↔ 27 | eşit |
| Olayı kapsayan öbek için alarm | 13/13 | – |
| Alarm başlangıcı olay aralığında | 13/13 | – |
| Alarm sayısı (tür bazında) | {'High CO2': 24, 'Temperature anomaly (K1)': 7, 'Power anomaly (K1)': 9, 'Water flow anomaly (K1)': 11} | – |
| Bina gücü ↔ sayaç, en büyük göreli fark | 8.17e-05 | – |
| Kampüs gücü çıktı sayısı (4.3 canlı deduplication=10s) | 1 | – |
| Kampüs gücü ↔ bina toplamı, en büyük mutlak fark (kW) | 0.00e+00 | – |

**S2 Parite eşikleri (|Δz| ≤ 1e-11, bayrak farkı 0): SAĞLANDI**

#### `data_s2` — tüm seriler

| Yöntem | Kesinlik 4.4 | Kesinlik 4.3 | Duyarlılık 4.4 | Duyarlılık 4.3 | **F1 4.4** | **F1 4.3** | ΔF1 | Olay 4.4 | Olay 4.3 | Yanlış alarm olayı 4.4 | Yanlış alarm olayı 4.3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| K0 (z-skoru, çevrimdışı) | 0.09 | 0.09 | 0.21 | 0.21 | 0.13 | 0.13 | +0.000 | 11/13 | 11/13 | 77 | 77 |
| K1 (platform düğümü) | 0.69 | 0.69 | 0.89 | 0.89 | 0.77 | 0.77 | +0.000 | 13/13 | 13/13 | 16 | 16 |

#### `data_s2` — yalnızca temperature

| Yöntem | Kesinlik 4.4 | Kesinlik 4.3 | Duyarlılık 4.4 | Duyarlılık 4.3 | **F1 4.4** | **F1 4.3** | ΔF1 | Olay 4.4 | Olay 4.3 | Yanlış alarm olayı 4.4 | Yanlış alarm olayı 4.3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| K0 (z-skoru, çevrimdışı) | 0.10 | 0.10 | 0.20 | 0.20 | 0.13 | 0.13 | +0.000 | 5/5 | 5/5 | 36 | 36 |
| K1 (platform düğümü) | 0.68 | 0.68 | 0.86 | 0.86 | 0.76 | 0.76 | +0.000 | 5/5 | 5/5 | 3 | 3 |

#### `data_s2` — yalnızca power_kw

| Yöntem | Kesinlik 4.4 | Kesinlik 4.3 | Duyarlılık 4.4 | Duyarlılık 4.3 | **F1 4.4** | **F1 4.3** | ΔF1 | Olay 4.4 | Olay 4.3 | Yanlış alarm olayı 4.4 | Yanlış alarm olayı 4.3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| K0 (z-skoru, çevrimdışı) | 0.08 | 0.08 | 0.28 | 0.28 | 0.13 | 0.13 | +0.000 | 2/4 | 2/4 | 20 | 20 |
| K1 (platform düğümü) | 0.59 | 0.59 | 0.86 | 0.86 | 0.70 | 0.70 | +0.000 | 4/4 | 4/4 | 6 | 6 |

#### `data_s2` — yalnızca flow_lpm

| Yöntem | Kesinlik 4.4 | Kesinlik 4.3 | Duyarlılık 4.4 | Duyarlılık 4.3 | **F1 4.4** | **F1 4.3** | ΔF1 | Olay 4.4 | Olay 4.3 | Yanlış alarm olayı 4.4 | Yanlış alarm olayı 4.3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| K0 (z-skoru, çevrimdışı) | 0.09 | 0.09 | 0.17 | 0.17 | 0.12 | 0.12 | +0.000 | 4/4 | 4/4 | 21 | 21 |
| K1 (platform düğümü) | 0.75 | 0.75 | 0.92 | 0.92 | 0.83 | 0.83 | +0.000 | 4/4 | 4/4 | 7 | 7 |
