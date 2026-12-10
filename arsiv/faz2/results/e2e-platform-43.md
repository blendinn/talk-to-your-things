# Faz 2 — Platformda K1 düğümü: uçtan uca ölçüm (taban platform 4.3.1.9)

Düğüm: `anomaly detection` (Java, ANALYTICS), varsayılan parametreler. Zincir: `K1 anomaly chain`. Her veri seti kendi cihazına, Faz 1'deki gibi ~20 mesaj/sn ile, örnek başına bir mesaj olarak gönderildi.

## Veri seti A (tasarım) — cihaz `anomaly-sensor-k1-a`

- **Tamlık:** ham telemetri 4320/4320; K1 çıktısı 4320/4320.
- **Parite (platform ↔ Python):** en büyük |Δz| = 4.39e-13; `anomaly` bayrağı farklı örnek: 0; `rule` farklı örnek: 0.

### tüm seri (indeks ≥ 61)

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (platform CF, yeniden işlenmiş) | 0.78 | 0.21 | 0.33 | 14/16 | 6/6 / 4/4 / 1/3 / 3/3 | 0 | 18 (6.1) |
| K1 (platform düğümü) | 0.92 | 0.89 | 0.90 | 16/16 | 6/6 / 4/4 / 3/3 / 3/3 | 0 | 4 (1.4) |

Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):

| Yöntem | spike | level_shift | drift | stuck |
|---|---|---|---|---|
| K0 (platform CF, yeniden işlenmiş) | 7/8 (88%) | 15/262 (6%) | 1/271 (0%) | 119/143 (83%) |
| K1 (platform düğümü) | 8/8 (100%) | 262/262 (100%) | 219/271 (81%) | 119/143 (83%) |

### ilk günden sonra (indeks ≥ 1440)

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (platform CF, yeniden işlenmiş) | 0.77 | 0.16 | 0.26 | 9/11 | 3/3 / 3/3 / 1/3 / 2/2 | 0 | 12 (6.0) |
| K1 (platform düğümü) | 0.91 | 0.87 | 0.89 | 11/11 | 3/3 / 3/3 / 3/3 / 2/2 | 0 | 4 (2.0) |

Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):

| Yöntem | spike | level_shift | drift | stuck |
|---|---|---|---|---|
| K0 (platform CF, yeniden işlenmiş) | 3/4 (75%) | 10/174 (6%) | 1/271 (0%) | 70/86 (81%) |
| K1 (platform düğümü) | 4/4 (100%) | 174/174 (100%) | 219/271 (81%) | 70/86 (81%) |

## Veri seti B (held-out) — cihaz `anomaly-sensor-k1-b`

- **Tamlık:** ham telemetri 4320/4320; K1 çıktısı 4320/4320.
- **Parite (platform ↔ Python):** en büyük |Δz| = 4.17e-13; `anomaly` bayrağı farklı örnek: 0; `rule` farklı örnek: 0.

### tüm seri (indeks ≥ 61)

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru, çevrimdışı) | 0.78 | 0.20 | 0.32 | 15/16 | 6/6 / 4/4 / 2/3 / 3/3 | 0 | 17 (5.7) |
| K1 (platform düğümü) | 0.65 | 0.73 | 0.68 | 15/16 | 6/6 / 4/4 / 2/3 / 3/3 | 0 | 7 (2.4) |

Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):

| Yöntem | spike | level_shift | drift | stuck |
|---|---|---|---|---|
| K0 (z-skoru, çevrimdışı) | 9/9 (100%) | 15/258 (6%) | 1/291 (0%) | 118/142 (83%) |
| K1 (platform düğümü) | 9/9 (100%) | 256/258 (99%) | 118/291 (41%) | 126/142 (89%) |

### ilk günden sonra (indeks ≥ 1440)

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru, çevrimdışı) | 0.82 | 0.29 | 0.43 | 11/11 | 6/6 / 2/2 / 1/1 / 2/2 | 0 | 10 (5.0) |
| K1 (platform düğümü) | 0.87 | 0.84 | 0.85 | 11/11 | 6/6 / 2/2 / 1/1 / 2/2 | 0 | 5 (2.5) |

Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):

| Yöntem | spike | level_shift | drift | stuck |
|---|---|---|---|---|
| K0 (z-skoru, çevrimdışı) | 9/9 (100%) | 8/114 (7%) | 0/111 (0%) | 80/96 (83%) |
| K1 (platform düğümü) | 9/9 (100%) | 114/114 (100%) | 74/111 (67%) | 80/96 (83%) |

## 4.4 ↔ 4.3 yan yana

### Veri seti A (tasarım)

| Ölçüt | 4.4 | 4.3 | Eşik |
|---|---:|---:|---|
| K1 çıktısı (tamlık) | 4320/4320 | 4320/4320 | – |
| en büyük \|Δz\| | 4.39e-13 | 4.39e-13 | ≤ 1e-11 |
| `anomaly` bayrağı farkı | 0 | 0 | 0 |
| `rule` farkı | 0 | 0 | 0 |

**Parite eşikleri: SAĞLANDI**

#### tüm seri (indeks ≥ 61)

| Yöntem | Kesinlik 4.4 | Kesinlik 4.3 | Duyarlılık 4.4 | Duyarlılık 4.3 | **F1 4.4** | **F1 4.3** | ΔF1 | Olay 4.4 | Olay 4.3 | Yanlış alarm olayı 4.4 | Yanlış alarm olayı 4.3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| K0 (platform CF, yeniden işlenmiş) | 0.78 | 0.78 | 0.21 | 0.21 | 0.33 | 0.33 | +0.000 | 14/16 | 14/16 | 18 | 18 |
| K1 (platform düğümü) | 0.92 | 0.92 | 0.89 | 0.89 | 0.90 | 0.90 | +0.000 | 16/16 | 16/16 | 4 | 4 |

#### ilk günden sonra (indeks ≥ 1440)

| Yöntem | Kesinlik 4.4 | Kesinlik 4.3 | Duyarlılık 4.4 | Duyarlılık 4.3 | **F1 4.4** | **F1 4.3** | ΔF1 | Olay 4.4 | Olay 4.3 | Yanlış alarm olayı 4.4 | Yanlış alarm olayı 4.3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| K0 (platform CF, yeniden işlenmiş) | 0.77 | 0.77 | 0.16 | 0.16 | 0.26 | 0.26 | +0.000 | 9/11 | 9/11 | 12 | 12 |
| K1 (platform düğümü) | 0.91 | 0.91 | 0.87 | 0.87 | 0.89 | 0.89 | +0.000 | 11/11 | 11/11 | 4 | 4 |

### Veri seti B (held-out)

| Ölçüt | 4.4 | 4.3 | Eşik |
|---|---:|---:|---|
| K1 çıktısı (tamlık) | 4320/4320 | 4320/4320 | – |
| en büyük \|Δz\| | 4.17e-13 | 4.17e-13 | ≤ 1e-11 |
| `anomaly` bayrağı farkı | 0 | 0 | 0 |
| `rule` farkı | 0 | 0 | 0 |

**Parite eşikleri: SAĞLANDI**

#### tüm seri (indeks ≥ 61)

| Yöntem | Kesinlik 4.4 | Kesinlik 4.3 | Duyarlılık 4.4 | Duyarlılık 4.3 | **F1 4.4** | **F1 4.3** | ΔF1 | Olay 4.4 | Olay 4.3 | Yanlış alarm olayı 4.4 | Yanlış alarm olayı 4.3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| K0 (z-skoru, çevrimdışı) | 0.78 | 0.78 | 0.20 | 0.20 | 0.32 | 0.32 | +0.000 | 15/16 | 15/16 | 17 | 17 |
| K1 (platform düğümü) | 0.65 | 0.65 | 0.73 | 0.73 | 0.68 | 0.68 | +0.000 | 15/16 | 15/16 | 7 | 7 |

#### ilk günden sonra (indeks ≥ 1440)

| Yöntem | Kesinlik 4.4 | Kesinlik 4.3 | Duyarlılık 4.4 | Duyarlılık 4.3 | **F1 4.4** | **F1 4.3** | ΔF1 | Olay 4.4 | Olay 4.3 | Yanlış alarm olayı 4.4 | Yanlış alarm olayı 4.3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| K0 (z-skoru, çevrimdışı) | 0.82 | 0.82 | 0.29 | 0.29 | 0.43 | 0.43 | +0.000 | 11/11 | 11/11 | 10 | 10 |
| K1 (platform düğümü) | 0.87 | 0.87 | 0.84 | 0.84 | 0.85 | 0.85 | +0.000 | 11/11 | 11/11 | 5 | 5 |
