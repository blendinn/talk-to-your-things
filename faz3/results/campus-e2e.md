# Faz 3 — Kampüs: platformda uçtan uca ölçüm

Düğüm: `anomaly detection` (hat tabanı, {'seasonalBasis': 'hat', 'hatKnots': 24, 'warmupSamples': 144, 'maxFlagRun': 144, 'flatWindow': 6}), kural zinciri `Campus K1 chain`. 12 cihaza 4 günlük veri ~60 mesaj/sn ile (4 iş parçacığı) örnek başına bir mesaj olarak gönderildi.

## 1. Tamlık ve parite

- K1 çıktısı: 6912/6912 örnek (eksik 0); izlenen seri sayısı 12.
- Platform ↔ Python: en büyük |Δz| = 0.00e+00; `anomaly` bayrağı farklı örnek: 0.

## 2. Başarı (etiketli olaylara karşı; ilk 61 örnek ölçüm dışı)

### tüm seriler

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru, çevrimdışı) | 0.03 | 0.07 | 0.04 | 10/13 | 6/6 / 2/4 / 1/2 / 1/1 | 0 | 85 (1.9) |
| K1 (platform düğümü) | 0.29 | 0.87 | 0.44 | 13/13 | 6/6 / 4/4 / 2/2 / 1/1 | 0 | 16 (0.4) |

### yalnızca temperature

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru, çevrimdışı) | 0.09 | 0.18 | 0.12 | 4/5 | 2/2 / 1/1 / 0/1 / 1/1 | 0 | 41 (1.9) |
| K1 (platform düğümü) | 0.77 | 0.86 | 0.81 | 5/5 | 2/2 / 1/1 / 1/1 / 1/1 | 0 | 0 (0.0) |

### yalnızca power_kw

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru, çevrimdışı) | 0.02 | 0.06 | 0.03 | 3/4 | 2/2 / 0/1 / 1/1 / 0/0 | 0 | 23 (2.1) |
| K1 (platform düğümü) | 0.18 | 0.88 | 0.29 | 4/4 | 2/2 / 1/1 / 1/1 / 0/0 | 0 | 6 (0.5) |

### yalnızca flow_lpm

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru, çevrimdışı) | 0.01 | 0.02 | 0.01 | 3/4 | 2/2 / 1/2 / 0/0 / 0/0 | 0 | 21 (1.9) |
| K1 (platform düğümü) | 0.29 | 0.88 | 0.44 | 4/4 | 2/2 / 2/2 / 0/0 / 0/0 | 0 | 10 (0.9) |

## 3. Alarmlar (ALARM calculated field, K1 çıktısından)

- Toplam alarm: 45; türe göre: {'High CO2': 16, 'Temperature anomaly (K1)': 5, 'Power anomaly (K1)': 8, 'Water flow anomaly (K1)': 16}.
- K1 bayrak öbeği sayısı (ölçüm bölgesinde): 29; K1 alarm sayısı: 29; alarmı bulunan öbek: 29/29 (alarm başlangıcı = öbeğin ilk örneği).
- Olayı kapsayan bir öbek için alarm üretilen olay: **13/13**; alarm başlangıcı doğrudan olay aralığında olan olay: 11/13 (fark: olay, daha önce başlamış bir yanlış alarm öbeğinin içinde kaldı).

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
| 9 | campus-yurt-energy | power_kw | spike | 0 | evet | 90 |
| 10 | campus-a-water | flow_lpm | level_shift | 1 | evet | - |
| 11 | campus-b-water | flow_lpm | spike | 1 | evet | - |
| 12 | campus-b-water | flow_lpm | spike | 0 | evet | 80 |
| 13 | campus-yurt-water | flow_lpm | level_shift | 1 | evet | - |

## 4. Toplam calculated field'lar (reprocessing sonrası)

- Bina gücü (`building_power_kw`) ↔ binanın enerji sayacı gücü: en büyük göreli fark 1.59e-04 (her binada tek enerji sayacı var). Bina başına çıktı sayısı: A Blok=576, B Blok=576, Yurt=576.
- Kampüs gücü (`campus_power_kw`) çıktı sayısı: 576.
- Kampüs gücü ↔ üç bina gücünün toplamı: karşılaştırılan zaman damgası 576, en büyük mutlak fark 0.000 kW.

