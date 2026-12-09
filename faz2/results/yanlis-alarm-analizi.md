# Faz 2 — K1 yanlış alarm ve kaçırılan olay analizi (çevrimdışı, varsayılan parametreler)

## A (tasarım) — K1

- Yanlış alarm olayı: 4 (ilk 1440 örnekte: 0, sonrasında: 4).

| başlangıç idx | uzunluk | tetikleyen kural(lar) |
|---|---|---|
| 1793 | 1 | cusum |
| 1969 | 3 | cusum |
| 2700 | 8 | cusum |
| 2732 | 1 | nokta |

- Kaçırılan olaylar: yok

## B (held-out) — K1

- Yanlış alarm olayı: 7 (ilk 1440 örnekte: 2, sonrasında: 5).

| başlangıç idx | uzunluk | tetikleyen kural(lar) |
|---|---|---|
| 556 | 80 | cusum |
| 687 | 142 | nokta+seri+cusum |
| 1574 | 1 | nokta |
| 2150 | 9 | cusum |
| 3018 | 2 | cusum |
| 3427 | 1 | cusum |
| 3901 | 1 | nokta |

- Kaçırılan olaylar: #1 drift (idx 181, 112 örnek)

## C (model uyumsuzluğu) — K1

- Yanlış alarm olayı: 19 (ilk 1440 örnekte: 5, sonrasında: 14).

| başlangıç idx | uzunluk | tetikleyen kural(lar) |
|---|---|---|
| 658 | 1 | cusum |
| 979 | 6 | cusum |
| 1002 | 3 | cusum |
| 1033 | 11 | cusum |
| 1270 | 176 | cusum |
| 1540 | 200 | nokta+seri+cusum |
| 1787 | 96 | cusum |
| 2265 | 162 | nokta+seri+cusum |
| 2434 | 42 | cusum |
| 2485 | 6 | cusum |
| 2629 | 1 | cusum |
| 2731 | 118 | cusum |
| 2929 | 99 | nokta+seri+cusum |
| 3034 | 143 | nokta+seri+cusum |
| 3271 | 19 | nokta+seri+cusum |
| 3295 | 63 | cusum |
| 3671 | 3 | cusum |
| 3767 | 168 | nokta+seri+cusum |
| 4065 | 255 | nokta+seri+cusum |

- Kaçırılan olaylar: #1 spike (idx 141, 2 örnek), #4 spike (idx 966, 2 örnek)

## C (model uyumsuzluğu) — K1 (2 harmonik)

- Yanlış alarm olayı: 2 (ilk 1440 örnekte: 1, sonrasında: 1).

| başlangıç idx | uzunluk | tetikleyen kural(lar) |
|---|---|---|
| 1270 | 3 | cusum |
| 1535 | 3 | cusum |

- Kaçırılan olaylar: #1 spike (idx 141, 2 örnek)

