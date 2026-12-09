# Faz 3 — K0 ↔ K1 kampüs F1: çok tohumlu tekrar

- 10 bağımsız sentetik veri seti (tohum 1000..1009, olay zamanları 0–49 örnek kaydırılmış), her biri 12 seri; ölçüm evaluate_campus_offline.py ile aynı ("tüm seriler" havuzu, nokta bazında).
- K1 ayarları bu veriler görülmeden seçildi. Aralık: ortalama ± t(0,975; n−1)·sd/√n.

| Yöntem | Ölçüt | Ortalama | Std. sapma | %95 GA | En düşük | En yüksek |
|---|---|---|---|---|---|---|
| K0 | precision | 0.09 | 0.02 | [0.07, 0.10] | 0.05 | 0.11 |
| K0 | recall | 0.17 | 0.04 | [0.14, 0.19] | 0.10 | 0.21 |
| K0 | f1 | 0.11 | 0.03 | [0.10, 0.13] | 0.07 | 0.14 |
| K1 | precision | 0.42 | 0.19 | [0.29, 0.55] | 0.26 | 0.74 |
| K1 | recall | 0.87 | 0.08 | [0.81, 0.93] | 0.66 | 0.94 |
| K1 | f1 | 0.55 | 0.16 | [0.43, 0.66] | 0.40 | 0.82 |

| tohum | kaydırma | K0 F1 | K1 F1 |
|---|---|---|---|
| 1000 | 0 | 0.14 | 0.46 |
| 1001 | 7 | 0.13 | 0.45 |
| 1002 | 14 | 0.12 | 0.75 |
| 1003 | 21 | 0.12 | 0.82 |
| 1004 | 28 | 0.14 | 0.42 |
| 1005 | 35 | 0.11 | 0.51 |
| 1006 | 42 | 0.07 | 0.48 |
| 1007 | 49 | 0.08 | 0.41 |
| 1008 | 6 | 0.13 | 0.40 |
| 1009 | 13 | 0.11 | 0.76 |
