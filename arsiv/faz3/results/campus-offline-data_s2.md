# Faz 3 — Kampüs verisi (data_s2): K0 ↔ K1 çevrimdışı ölçüm

- 12 izlenen seri, 13 anomali olayı, örnek aralığı 10 dk, ilk 61 örnek ölçüm dışı.
- K1 ayarları: {'seasonalBasis': 'hat', 'hatKnots': 24, 'warmupSamples': 144, 'maxFlagRun': 144, 'flatWindow': 6} (veri görülmeden seçildi); donma eşiği: temperature=0.01, power_kw=0.01, flow_lpm=0.0.

## tüm seriler

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru) | 0.09 | 0.21 | 0.13 | 11/13 | 5/6 / 3/4 / 2/2 / 1/1 | 0 | 77 (1.8) |
| K1 (düğüm) | 0.69 | 0.89 | 0.77 | 13/13 | 6/6 / 4/4 / 2/2 / 1/1 | 0 | 16 (0.4) |

Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):

| Yöntem | spike | level_shift | drift | stuck |
|---|---|---|---|---|
| K0 (z-skoru) | 5/6 (83%) | 19/132 (14%) | 14/54 (26%) | 4/12 (33%) |
| K1 (düğüm) | 6/6 (100%) | 124/132 (94%) | 43/54 (80%) | 8/12 (67%) |

## yalnızca temperature

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru) | 0.10 | 0.20 | 0.13 | 5/5 | 2/2 / 1/1 / 1/1 / 1/1 | 0 | 36 (1.6) |
| K1 (düğüm) | 0.68 | 0.86 | 0.76 | 5/5 | 2/2 / 1/1 / 1/1 / 1/1 | 0 | 3 (0.1) |

Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):

| Yöntem | spike | level_shift | drift | stuck |
|---|---|---|---|---|
| K0 (z-skoru) | 2/2 (100%) | 4/18 (22%) | 1/24 (4%) | 4/12 (33%) |
| K1 (düğüm) | 2/2 (100%) | 18/18 (100%) | 20/24 (83%) | 8/12 (67%) |

## yalnızca power_kw

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru) | 0.08 | 0.28 | 0.13 | 2/4 | 1/2 / 0/1 / 1/1 / 0/0 | 40 | 20 (1.8) |
| K1 (düğüm) | 0.59 | 0.86 | 0.70 | 4/4 | 2/2 / 1/1 / 1/1 / 0/0 | 0 | 6 (0.5) |

Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):

| Yöntem | spike | level_shift | drift | stuck |
|---|---|---|---|---|
| K0 (z-skoru) | 1/2 (50%) | 0/18 (0%) | 13/30 (43%) | 0/0 |
| K1 (düğüm) | 2/2 (100%) | 18/18 (100%) | 23/30 (77%) | 0/0 |

## yalnızca flow_lpm

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru) | 0.09 | 0.17 | 0.12 | 4/4 | 2/2 / 2/2 / 0/0 / 0/0 | 0 | 21 (1.9) |
| K1 (düğüm) | 0.75 | 0.92 | 0.83 | 4/4 | 2/2 / 2/2 / 0/0 / 0/0 | 0 | 7 (0.6) |

Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):

| Yöntem | spike | level_shift | drift | stuck |
|---|---|---|---|---|
| K0 (z-skoru) | 2/2 (100%) | 15/96 (16%) | 0/0 | 0/0 |
| K1 (düğüm) | 2/2 (100%) | 88/96 (92%) | 0/0 | 0/0 |

## Olay bazında (tespit gecikmesi dk, '-' = kaçırıldı)

| # | cihaz | anahtar | tür | büyüklük | süre (örnek) | K0 | K1 |
|---|---|---|---|---|---|---|---|
| 1 | campus-a-101-env | temperature | drift | 3.5 | 24 | 200 | 40 |
| 2 | campus-a-201-env | temperature | stuck | 0.0 | 12 | 80 | 40 |
| 3 | campus-b-101-env | temperature | level_shift | 2.5 | 18 | 0 | 0 |
| 4 | campus-yurt-101-env | temperature | spike | 4.0 | 1 | 0 | 0 |
| 5 | campus-yurt-101-env | temperature | spike | -3.5 | 1 | 0 | 0 |
| 6 | campus-a-energy | power_kw | spike | 45.0 | 1 | - | 0 |
| 7 | campus-a-energy | power_kw | level_shift | 20.0 | 18 | - | 0 |
| 8 | campus-b-energy | power_kw | drift | 28.0 | 30 | 40 | 70 |
| 9 | campus-yurt-energy | power_kw | spike | 40.0 | 1 | 0 | 0 |
| 10 | campus-a-water | flow_lpm | level_shift | 4.0 | 60 | 430 | 80 |
| 11 | campus-b-water | flow_lpm | spike | 25.0 | 1 | 0 | 0 |
| 12 | campus-b-water | flow_lpm | spike | 30.0 | 1 | 0 | 0 |
| 13 | campus-yurt-water | flow_lpm | level_shift | 6.0 | 36 | 0 | 0 |

