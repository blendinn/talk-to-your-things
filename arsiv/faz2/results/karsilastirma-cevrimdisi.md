# Faz 2 — Kademe 0 ↔ Kademe 1 çevrimdışı karşılaştırma

K1 parametreleri: period_sec=86400.0, harmonics=1, lam=0.999, warmup=360, alpha=0.02, k_point=4.0, k_run=3.0, n_run=3, cusum_k=0.5, cusum_h=8.0, cusum_cap=12.0, calm_z=1.0, n_calm=3, flat_window=10, flat_std=0.01, min_sigma=0.05, max_flag_run=360, rls_init=1000.0

K0: son 61 örnekte z-skoru (eşik 3) + donma kuralı (Faz 1'deki platform CF'sinin Python karşılığı).
K1: harmonik regresyon (RLS) tabanlı artık + nokta/seri/CUSUM/donma kuralları (k1_reference.py).

## Veri seti A (tasarım)

- 4320 örnek, 16 olay, 684 etiketli örnek; seed=20261121, gürültü=0.3, genlik=4.0, faz=8.0 sa, 2. harmonik=0.0.

### tüm seri (indeks ≥ 61)

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru CF) | 0.78 | 0.21 | 0.33 | 14/16 | 6/6 / 4/4 / 1/3 / 3/3 | 0 | 18 (6.1) |
| K1 (RLS + CUSUM) | 0.92 | 0.89 | 0.90 | 16/16 | 6/6 / 4/4 / 3/3 / 3/3 | 0 | 4 (1.4) |

Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):

| Yöntem | spike | level_shift | drift | stuck |
|---|---|---|---|---|
| K0 (z-skoru CF) | 7/8 (88%) | 15/262 (6%) | 1/271 (0%) | 119/143 (83%) |
| K1 (RLS + CUSUM) | 8/8 (100%) | 262/262 (100%) | 219/271 (81%) | 119/143 (83%) |

### ilk günden sonra (indeks ≥ 1440)

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru CF) | 0.77 | 0.16 | 0.26 | 9/11 | 3/3 / 3/3 / 1/3 / 2/2 | 0 | 12 (6.0) |
| K1 (RLS + CUSUM) | 0.91 | 0.87 | 0.89 | 11/11 | 3/3 / 3/3 / 3/3 / 2/2 | 0 | 4 (2.0) |

Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):

| Yöntem | spike | level_shift | drift | stuck |
|---|---|---|---|---|
| K0 (z-skoru CF) | 3/4 (75%) | 10/174 (6%) | 1/271 (0%) | 70/86 (81%) |
| K1 (RLS + CUSUM) | 4/4 (100%) | 174/174 (100%) | 219/271 (81%) | 70/86 (81%) |

### Olay bazında (tüm seri): tespit gecikmesi (dk), '-' = kaçırıldı

| # | tür | başlangıç idx | uzunluk | K0 (z-skoru CF) | K1 (RLS + CUSUM) |
|---|---|---|---|---|---|
| 1 | stuck | 221 | 57 | 8 | 8 |
| 2 | spike | 493 | 1 | 0 | 0 |
| 3 | spike | 738 | 1 | 0 | 0 |
| 4 | level_shift | 884 | 88 | 0 | 0 |
| 5 | spike | 1289 | 2 | 0 | 0 |
| 6 | spike | 1497 | 1 | 0 | 0 |
| 7 | drift | 1695 | 93 | - | 20 |
| 8 | spike | 1962 | 2 | 0 | 0 |
| 9 | stuck | 2139 | 52 | 8 | 8 |
| 10 | level_shift | 2470 | 54 | 0 | 0 |
| 11 | level_shift | 2650 | 45 | 0 | 0 |
| 12 | drift | 2988 | 61 | - | 13 |
| 13 | level_shift | 3163 | 75 | 0 | 0 |
| 14 | spike | 3449 | 1 | 0 | 0 |
| 15 | stuck | 3644 | 34 | 8 | 8 |
| 16 | drift | 3893 | 117 | 112 | 19 |

## Veri seti B (held-out)

- 4320 örnek, 16 olay, 700 etiketli örnek; seed=777, gürültü=0.4, genlik=3.0, faz=5.0 sa, 2. harmonik=0.0.

### tüm seri (indeks ≥ 61)

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru CF) | 0.78 | 0.20 | 0.32 | 15/16 | 6/6 / 4/4 / 2/3 / 3/3 | 0 | 17 (5.7) |
| K1 (RLS + CUSUM) | 0.65 | 0.73 | 0.68 | 15/16 | 6/6 / 4/4 / 2/3 / 3/3 | 0 | 7 (2.4) |

Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):

| Yöntem | spike | level_shift | drift | stuck |
|---|---|---|---|---|
| K0 (z-skoru CF) | 9/9 (100%) | 15/258 (6%) | 1/291 (0%) | 118/142 (83%) |
| K1 (RLS + CUSUM) | 9/9 (100%) | 256/258 (99%) | 118/291 (41%) | 126/142 (89%) |

### ilk günden sonra (indeks ≥ 1440)

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru CF) | 0.82 | 0.29 | 0.43 | 11/11 | 6/6 / 2/2 / 1/1 / 2/2 | 0 | 10 (5.0) |
| K1 (RLS + CUSUM) | 0.87 | 0.84 | 0.85 | 11/11 | 6/6 / 2/2 / 1/1 / 2/2 | 0 | 5 (2.5) |

Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):

| Yöntem | spike | level_shift | drift | stuck |
|---|---|---|---|---|
| K0 (z-skoru CF) | 9/9 (100%) | 8/114 (7%) | 0/111 (0%) | 80/96 (83%) |
| K1 (RLS + CUSUM) | 9/9 (100%) | 114/114 (100%) | 74/111 (67%) | 80/96 (83%) |

### Olay bazında (tüm seri): tespit gecikmesi (dk), '-' = kaçırıldı

| # | tür | başlangıç idx | uzunluk | K0 (z-skoru CF) | K1 (RLS + CUSUM) |
|---|---|---|---|---|---|
| 1 | drift | 181 | 112 | - | - |
| 2 | level_shift | 465 | 86 | 0 | 2 |
| 3 | stuck | 636 | 46 | 8 | 0 |
| 4 | drift | 938 | 68 | 26 | 24 |
| 5 | level_shift | 1220 | 58 | 0 | 0 |
| 6 | stuck | 1451 | 49 | 8 | 8 |
| 7 | spike | 1698 | 1 | 0 | 0 |
| 8 | spike | 1918 | 2 | 0 | 0 |
| 9 | spike | 2144 | 1 | 0 | 0 |
| 10 | drift | 2392 | 111 | 111 | 37 |
| 11 | spike | 2651 | 1 | 0 | 0 |
| 12 | spike | 3011 | 2 | 0 | 0 |
| 13 | level_shift | 3128 | 63 | 0 | 0 |
| 14 | level_shift | 3371 | 51 | 0 | 0 |
| 15 | spike | 3740 | 2 | 0 | 0 |
| 16 | stuck | 3937 | 47 | 8 | 8 |

## Veri seti C (model uyumsuzluğu)

- 4320 örnek, 16 olay, 718 etiketli örnek; seed=4242, gürültü=0.35, genlik=3.5, faz=3.0 sa, 2. harmonik=1.2.

### tüm seri (indeks ≥ 61)

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru CF) | 0.76 | 0.16 | 0.27 | 15/16 | 5/6 / 4/4 / 3/3 / 3/3 | 0 | 10 (3.4) |
| K1 (RLS + CUSUM) | 0.27 | 0.84 | 0.41 | 14/16 | 4/6 / 4/4 / 3/3 / 3/3 | 2 | 19 (6.4) |
| K1 (2 harmonik) | 0.94 | 0.90 | 0.92 | 15/16 | 5/6 / 4/4 / 3/3 / 3/3 | 0 | 2 (0.7) |

Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):

| Yöntem | spike | level_shift | drift | stuck |
|---|---|---|---|---|
| K0 (z-skoru CF) | 7/9 (78%) | 12/337 (4%) | 0/250 (0%) | 99/122 (81%) |
| K1 (RLS + CUSUM) | 4/9 (44%) | 317/337 (94%) | 175/250 (70%) | 106/122 (87%) |
| K1 (2 harmonik) | 7/9 (78%) | 337/337 (100%) | 201/250 (80%) | 99/122 (81%) |

### ilk günden sonra (indeks ≥ 1440)

| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) | Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |
|---|---|---|---|---|---|---|---|
| K0 (z-skoru CF) | 0.77 | 0.18 | 0.29 | 10/11 | 1/2 / 3/3 / 3/3 / 3/3 | 8 | 9 (4.5) |
| K1 (RLS + CUSUM) | 0.27 | 0.85 | 0.41 | 11/11 | 2/2 / 3/3 / 3/3 / 3/3 | 2 | 15 (7.5) |
| K1 (2 harmonik) | 0.94 | 0.88 | 0.91 | 11/11 | 2/2 / 3/3 / 3/3 / 3/3 | 7 | 1 (0.5) |

Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):

| Yöntem | spike | level_shift | drift | stuck |
|---|---|---|---|---|
| K0 (z-skoru CF) | 2/3 (67%) | 11/247 (4%) | 0/250 (0%) | 99/122 (81%) |
| K1 (RLS + CUSUM) | 2/3 (67%) | 245/247 (99%) | 175/250 (70%) | 106/122 (87%) |
| K1 (2 harmonik) | 3/3 (100%) | 247/247 (100%) | 201/250 (80%) | 99/122 (81%) |

### Olay bazında (tüm seri): tespit gecikmesi (dk), '-' = kaçırıldı

| # | tür | başlangıç idx | uzunluk | K0 (z-skoru CF) | K1 (RLS + CUSUM) | K1 (2 harmonik) |
|---|---|---|---|---|---|---|
| 1 | spike | 141 | 2 | 0 | - | - |
| 2 | spike | 395 | 1 | 0 | 0 | 0 |
| 3 | spike | 806 | 1 | 0 | 0 | 0 |
| 4 | spike | 966 | 2 | 0 | - | 0 |
| 5 | level_shift | 1175 | 90 | 0 | 3 | 0 |
| 6 | stuck | 1489 | 41 | 8 | 8 | 8 |
| 7 | stuck | 1740 | 42 | 7 | 0 | 7 |
| 8 | stuck | 1928 | 39 | 8 | 8 | 8 |
| 9 | drift | 2183 | 77 | 77 | 6 | 12 |
| 10 | spike | 2427 | 2 | 0 | 0 | 0 |
| 11 | drift | 2633 | 93 | 93 | 39 | 22 |
| 12 | spike | 3028 | 1 | - | 0 | 0 |
| 13 | level_shift | 3177 | 89 | 0 | 0 | 0 |
| 14 | level_shift | 3423 | 85 | 0 | 2 | 0 |
| 15 | level_shift | 3689 | 73 | 0 | 0 | 0 |
| 16 | drift | 3980 | 80 | 80 | 30 | 15 |

