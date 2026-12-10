# Faz 4 — Yük ve gecikme testi: özet

Tek makine (WSL2, 16 mantıksal işlemci), taban platform 4.4.0.2 (heap `-Xmx1536M`), PostgreSQL aynı makinede, yük üreteci aynı makinede.
Sentetik veri, her koşu 5 sn ısınma + 30 sn ölçüm, toplam 50 koşu, ölçülen yaklaşık 2,25 milyon ileti.
Yöntem ve sınırlamalar: `../README.md` ve `../../NOTLAR.md` (Bölüm 10). Ham veri: `runs.jsonl` (koşu başına bir satır).

## Başlıca sonuçlar

1. **Kaydetme yolu çok yüksek hızları kaldırıyor.** Asgari zincir (`min`) ve varsayılan kök zincir (`root`) 20 cihazdan 12.800 ileti/sn'ye kadar
   **%100 kayıtla** çalıştı (denenen en yüksek hız; taban platform 2,1–2,7 çekirdek kullandı, yük üreteci 2,8–3,8 çekirdek). Arayüze ulaşma gecikmesi
   (cihazdan WebSocket bildirimine) hızdan neredeyse bağımsız: ortanca ~130–150 ms, p99 ~200 ms. Bu taban büyük ölçüde `sql.ts.batch_max_delay = 100 ms` ve
   `sql.ts_latest.batch_max_delay = 50 ms` toplu yazma gecikmelerinden geliyor (yapılandırma: `platform-config.txt`).
2. **K1 Java düğümü 6.400 ileti/sn'ye kadar eksiksiz ve ölçülebilir gecikmeyle çalıştı** (türev anahtar `k1_zscore`: ortanca 264 ms, p99 379 ms) ve 12.800 ileti/sn'de
   de tüm çıktıları kaydetti (gecikme ölçülemedi, aşağıya bakın). Marjinal CPU maliyeti yaklaşık **0,33 ms/ileti**, kök zincirde 0,21 ms/ileti.
   Yani düğüm ~%60 daha fazla CPU harcıyor ve ham veriyi hıza göre ~50–110 ms daha geç görünür kılıyor (400–3.200 ileti/sn); ikinci kayıt düğümü ileti başına 5 ek satır yazıyor (hipotez: gecikme artışının nedeni bu, doğrulanmadı).
3. **K0 calculated field yolu çok daha düşük hızda sınıra dayanıyor.** 20 cihazda 200 ileti/sn'ye kadar çıktıların %99,9'unu üretti ama ortanca gecikme **~0,6–0,7 sn**;
   400/sn'de %87,6, 800/sn'de %80,1, 1600/sn'de %72,2 çıktı kaydedildi ve çıktı birikimi başladı (ortanca gecikme 10,8 sn, 24,4 sn).
   K1 düğümüne göre en az **32 kat daha düşük** kaldırılan hız, aynı hızda **4–7 kat daha yüksek** ortanca gecikme (50–400 ileti/sn).
4. **CF sınırı toplam hızdan çok cihaz başına hıza bağlı** (Deney 2): 400 ileti/sn'de 5 cihazda (80/cihaz/sn) %70,9, 20 cihazda (20/cihaz/sn) %87,6, 50 cihazda (8/cihaz/sn) %100 çıktı.
   Faz 1'deki "tek cihaz 18–23 ileti/sn'de %11–23 çıktı kaybı" bulgusuyla uyumlu.
5. **CF gecikmesi ayarla düşürülebiliyor, verimi düşmüyor** (Deney 3): `TB_QUEUE_CF_POLL_INTERVAL_MS` 1000 → 100 ms: ≤200 ileti/sn'de ortanca 0,60–0,69 sn → 0,20–0,25 sn,
   p95 1,1 sn → 0,28–0,36 sn; bedeli taban platform'un +0,1–0,2 çekirdek CPU'su. 400 ve 800 ileti/sn'deki tamlık değişmedi (%85,5 ve %79,9): yoklama aralığı verimi değil, yalnızca gecikmeyi belirliyor.
6. **WebSocket (arayüze itme) kanalının kendi sınırı var.** 12.800 ileti/sn'de taban platform oturumu `1008 "Max pending updates limit reached!"` ile kapattı
   (`server.ws.max_queue_messages_per_session`, varsayılan 1000). Kayıt etkilenmedi (REST sayımı %100). Daha düşük hızlarda da WS bildirim oranı bazı koşularda %76–%95'e düştü; nedeni araştırılmadı.
7. **Ortam bulgusu (sonuçları etkiledi):** WSL2 sanal makinesi her ~35,5 sn'de ~3,1 sn donuyor (duvar saati ileri atlıyor, tekdüze saat geride kalıyor).
   Atlama anında uçuşta olan iletilerin gecikmesi sahte olarak ~3 sn şişiyor; bu iletiler gecikme istatistiğinden çıkarıldı (50 koşuda toplam 59.148 ileti, sütun "dışlanan"; kayıt/tamlık sayımları etkilenmiyor).
   Düzeltmeden önceki ilk deneme `ilk-deneme/` altında duruyor: p99 değerlerinde ~3,4 sn'lik yapay tepeler var.

## Tablo notları

- Gecikme: cihazın gönderim anı → WebSocket bildirimi (ms). "ham" = `temperature`, "türev" = `k1_zscore` (k1) / `zscore` (cf).
- Parantezli gecikme değerleri: o koşuda WS bildirimlerinin %90'ından azı ulaştı (örneklem küçük ya da eksik).
- "kaldırdı": ham ve türev kayıt ≥ %99, türev ortanca gecikme ≤ 1 sn, son iletiden sonra birikim ≤ 10 sn; `?` = WS kapandığı için gecikme ölçülemedi.
- CPU-ms/ileti = taban platform çekirdeği × 1000 / hız; düşük hızlarda sabit taban (~0,2 çekirdek) yüzünden şişer. Marjinal maliyet için aşağıdaki doğrusal uyum daha anlamlı.
- "diğer çekirdek" = makine − taban platform − üreteç (çoğunlukla PostgreSQL). "dışlanan" = saat atlaması yüzünden gecikme hesabından çıkarılan bildirim sayısı.
- K1 12.800/sn koşusunda taban platform ve üreteç ikisi de ~4 çekirdeğe dayandı; bu uçta makine paylaşımı belirleyici olabilir.

---


## Deney 1: dört yol x hız merdiveni (20 cihaz)

### Koşular

| yol | cihaz | hedef ileti/sn | cihaz başına | ham kayıt | türev kayıt | ham p50 / p99 (ms) | türev p50 / p95 / p99 (ms) | WS ham / türev | birikim (sn) | TB çekirdek | diğer çekirdek | üreteç çekirdek | CPU-ms/ileti | dışlanan | kaldırdı |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:--:|
| min (yalnızca kaydet) | 20 | 50 | 2.5 | 100.0% | – | 74 / 149 | – / – / – | 100.0% / – | 0.0 | 0.19 | 0.00 | 0.03 | 3.84 | 5 | ✓ |
| min (yalnızca kaydet) | 20 | 100 | 5.0 | 100.0% | – | 94 / 183 | – / – / – | 100.0% / – | 0.0 | 0.23 | 0.00 | 0.05 | 2.26 | 10 | ✓ |
| min (yalnızca kaydet) | 20 | 200 | 10.0 | 100.0% | – | 123 / 201 | – / – / – | 100.0% / – | 0.0 | 0.28 | 0.00 | 0.09 | 1.39 | 25 | ✓ |
| min (yalnızca kaydet) | 20 | 400 | 20.0 | 100.0% | – | 134 / 200 | – / – / – | 96.5% / – | 0.0 | 0.33 | 0.13 | 0.16 | 0.81 | 4 | ✓ |
| min (yalnızca kaydet) | 20 | 800 | 40.0 | 100.0% | – | 135 / 200 | – / – / – | 100.0% / – | 0.0 | 0.44 | 0.04 | 0.28 | 0.55 | 109 | ✓ |
| min (yalnızca kaydet) | 20 | 1600 | 80.0 | 100.0% | – | 136 / 200 | – / – / – | 94.8% / – | 0.0 | 0.65 | 0.00 | 0.56 | 0.41 | 190 | ✓ |
| min (yalnızca kaydet) | 20 | 3200 | 160.0 | 100.0% | – | 139 / 200 | – / – / – | 99.7% / – | 0.0 | 1.02 | 0.00 | 1.04 | 0.32 | 451 | ✓ |
| min (yalnızca kaydet) | 20 | 6400 | 320.0 | 100.0% | – | (154) / (207) | – / – / – | 86.0% / – | 0.0 | 1.55 | 0.00 | 1.94 | 0.24 | 724 | ✓ |
| min (yalnızca kaydet) | 20 | 12800 | 640.0 | 100.0% | – | 148 / 210 | – / – / – | 98.7% / – | 0.0 | 2.66 | 0.00 | 3.75 | 0.21 | 1704 | ✓ |
| root (kök zincir) | 20 | 50 | 2.5 | 100.0% | – | 98 / 164 | – / – / – | 100.0% / – | 0.0 | 0.20 | 0.02 | 0.03 | 3.96 | 4 | ✓ |
| root (kök zincir) | 20 | 100 | 5.0 | 100.0% | – | 103 / 199 | – / – / – | 100.0% / – | 0.0 | 0.24 | 0.00 | 0.05 | 2.38 | 11 | ✓ |
| root (kök zincir) | 20 | 200 | 10.0 | 100.0% | – | 129 / 200 | – / – / – | 100.0% / – | 0.0 | 0.27 | 0.00 | 0.09 | 1.33 | 23 | ✓ |
| root (kök zincir) | 20 | 400 | 20.0 | 100.0% | – | 134 / 200 | – / – / – | 99.8% / – | 0.0 | 0.33 | 0.10 | 0.18 | 0.81 | 0 | ✓ |
| root (kök zincir) | 20 | 800 | 40.0 | 100.0% | – | 126 / 200 | – / – / – | 99.4% / – | 0.0 | 0.46 | 0.04 | 0.32 | 0.57 | 114 | ✓ |
| root (kök zincir) | 20 | 1600 | 80.0 | 100.0% | – | 133 / 201 | – / – / – | 96.0% / – | 0.0 | 0.56 | 0.00 | 0.50 | 0.35 | 159 | ✓ |
| root (kök zincir) | 20 | 3200 | 160.0 | 100.0% | – | (136) / (201) | – / – / – | 76.1% / – | 0.0 | 0.93 | 0.00 | 0.90 | 0.29 | 361 | ✓ |
| root (kök zincir) | 20 | 6400 | 320.0 | 100.0% | – | 148 / 207 | – / – / – | 100.0% / – | 0.0 | 1.54 | 0.00 | 1.98 | 0.24 | 935 | ✓ |
| root (kök zincir) | 20 | 12800 | 640.0 | 100.0% | – | (163) / (227) | – / – / – | 1.4% / – | 0.0 | 2.10 | 0.00 | 2.83 | 0.16 | 0 | ? |
| k1 (K1 düğümü) | 20 | 50 | 2.5 | 100.0% | 100.0% | 83 / 168 | 86 / 137 / 172 | 100.0% / 100.0% | 0.0 | 0.18 | 0.09 | 0.02 | 3.58 | 5 | ✓ |
| k1 (K1 düğümü) | 20 | 100 | 5.0 | 100.0% | 100.0% | 98 / 174 | 100 / 164 / 174 | 100.0% / 100.0% | 0.0 | 0.26 | 0.00 | 0.05 | 2.60 | 24 | ✓ |
| k1 (K1 düğümü) | 20 | 200 | 10.0 | 100.0% | 100.0% | 159 / 298 | 159 / 281 / 298 | 100.0% / 100.0% | 0.0 | 0.31 | 0.16 | 0.09 | 1.53 | 54 | ✓ |
| k1 (K1 düğümü) | 20 | 400 | 20.0 | 100.0% | 100.0% | 187 / 299 | 187 / 286 / 299 | 99.2% / 98.2% | 0.0 | 0.33 | 0.03 | 0.14 | 0.83 | 0 | ✓ |
| k1 (K1 düğümü) | 20 | 800 | 40.0 | 100.0% | 100.0% | 236 / 300 | 237 / 295 / 301 | 100.0% / 100.0% | 0.0 | 0.52 | 0.15 | 0.32 | 0.65 | 424 | ✓ |
| k1 (K1 düğümü) | 20 | 1600 | 80.0 | 100.0% | 100.0% | 251 / 305 | 253 / 299 / 307 | 100.0% / 100.0% | 0.0 | 0.99 | 0.33 | 0.86 | 0.62 | 670 | ✓ |
| k1 (K1 düğümü) | 20 | 3200 | 160.0 | 100.0% | 100.0% | 249 / 321 | 252 / 304 / 332 | 100.0% / 100.0% | 0.0 | 1.37 | 0.16 | 1.34 | 0.43 | 1406 | ✓ |
| k1 (K1 düğümü) | 20 | 6400 | 320.0 | 100.0% | 100.0% | 255 / 367 | 264 / 334 / 379 | 91.4% / 90.1% | 0.0 | 2.32 | 0.32 | 2.58 | 0.36 | 2810 | ✓ |
| k1 (K1 düğümü) | 20 | 12800 | 640.0 | 100.0% | 100.0% | - / - | - / - / - | 0.0% / 0.0% | - | 4.00 | 0.00 | 4.00 | 0.31 | 0 | ? |
| cf (K0 calculated field) | 20 | 50 | 2.5 | 100.0% | 100.0% | 67 / 147 | 602 / 1078 / 1124 | 100.0% / 93.2% | 0.0 | 0.27 | 0.21 | 0.03 | 5.48 | 35 | ✓ |
| cf (K0 calculated field) | 20 | 100 | 5.0 | 100.0% | 100.0% | 91 / 196 | (633) / (1119) / (1188) | 100.0% / 83.5% | 0.0 | 0.37 | 0.11 | 0.05 | 3.73 | 89 | ✓ |
| cf (K0 calculated field) | 20 | 200 | 10.0 | 100.0% | 99.9% | 128 / 198 | 691 / 1139 / 1195 | 100.0% / 94.7% | 0.0 | 0.52 | 0.17 | 0.10 | 2.60 | 156 | ✓ |
| cf (K0 calculated field) | 20 | 400 | 20.0 | 100.0% | 87.6% | 139 / 200 | (864) / (2006) / (2699) | 100.0% / 82.7% | 0.0 | 0.78 | 0.10 | 0.19 | 1.95 | 315 | ✗ |
| cf (K0 calculated field) | 20 | 800 | 40.0 | 100.0% | 80.1% | 137 / 199 | (10799) / (17217) / (18413) | 99.4% / 76.8% | 45.2 | 0.81 | 0.08 | 0.32 | 1.01 | 7885 | ✗ |
| cf (K0 calculated field) | 20 | 1600 | 80.0 | 100.0% | 72.2% | 143 / 201 | (24394) / (30435) / (30640) | 100.0% / 70.5% | 92.6 | 1.11 | 0.00 | 0.62 | 0.69 | 28401 | ✗ |

### Kaldırılan hız

| yol | kaldırdığı en yüksek hız (ileti/sn) | ilk kaldıramadığı hız | not |
|---|---:|---:|---|
| min (yalnızca kaydet) | 12800 | - | denenen en yüksek hıza kadar kaldırdı |
| root (kök zincir) | 6400 | - | 12800/sn: WS kapandı, gecikme ölçülemedi (kayıt 100.0%) |
| k1 (K1 düğümü) | 6400 | - | 12800/sn: WS kapandı, gecikme ölçülemedi (kayıt 100.0%) |
| cf (K0 calculated field) | 200 | 400 |  |

### Marjinal CPU maliyeti

| yol | taban CPU (çekirdek, hız=0'a ekstrapolasyon) | marjinal CPU (ms/ileti) | kullanılan hızlar |
|---|---:|---:|---|
| min (yalnızca kaydet) | 0.29 | 0.190 | 100–12800 (8 nokta) |
| root (kök zincir) | 0.25 | 0.205 | 100–6400 (7 nokta) |
| k1 (K1 düğümü) | 0.27 | 0.329 | 100–6400 (7 nokta) |

---

## Deney 2: cihaz sayısı etkisi (aynı toplam hız, farklı cihaz sayısı; 20 cihaz için Deney 1'e bakın)

### Koşular

| yol | cihaz | hedef ileti/sn | cihaz başına | ham kayıt | türev kayıt | ham p50 / p99 (ms) | türev p50 / p95 / p99 (ms) | WS ham / türev | birikim (sn) | TB çekirdek | diğer çekirdek | üreteç çekirdek | CPU-ms/ileti | dışlanan | kaldırdı |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:--:|
| min (yalnızca kaydet) | 5 | 100 | 20.0 | 100.0% | – | 151 / 201 | – / – / – | 100.0% / – | 0.0 | 0.19 | 0.10 | 0.04 | 1.91 | 14 | ✓ |
| min (yalnızca kaydet) | 50 | 100 | 2.0 | 100.0% | – | 91 / 181 | – / – / – | 100.0% / – | 0.0 | 0.23 | 0.00 | 0.05 | 2.33 | 10 | ✓ |
| min (yalnızca kaydet) | 5 | 400 | 80.0 | 100.0% | – | 151 / 200 | – / – / – | 100.0% / – | 0.0 | 0.30 | 0.00 | 0.12 | 0.74 | 66 | ✓ |
| min (yalnızca kaydet) | 50 | 400 | 8.0 | 100.0% | – | 128 / 199 | – / – / – | 100.0% / – | 0.0 | 0.31 | 0.00 | 0.14 | 0.79 | 45 | ✓ |
| k1 (K1 düğümü) | 5 | 100 | 20.0 | 100.0% | 100.0% | 200 / 300 | 201 / 295 / 300 | 100.0% / 100.0% | 0.0 | 0.22 | 0.00 | 0.05 | 2.21 | 36 | ✓ |
| k1 (K1 düğümü) | 50 | 100 | 2.0 | 100.0% | 100.0% | 74 / 184 | 77 / 167 / 184 | 100.0% / 100.0% | 0.0 | 0.28 | 0.00 | 0.06 | 2.80 | 2 | ✓ |
| k1 (K1 düğümü) | 5 | 400 | 80.0 | 100.0% | 100.0% | 249 / 393 | 250 / 301 / 412 | 99.2% / 99.7% | 0.0 | 0.40 | 0.00 | 0.17 | 0.99 | 194 | ✓ |
| k1 (K1 düğümü) | 50 | 400 | 8.0 | 100.0% | 100.0% | 215 / 300 | 215 / 287 / 300 | 100.0% / 100.0% | 0.0 | 0.39 | 0.11 | 0.18 | 0.98 | 178 | ✓ |
| cf (K0 calculated field) | 5 | 100 | 20.0 | 100.0% | 92.5% | 151 / 199 | (748) / (1164) / (1198) | 100.0% / 85.3% | 0.0 | 0.29 | 0.00 | 0.05 | 2.88 | 2 | ✗ |
| cf (K0 calculated field) | 50 | 100 | 2.0 | 100.0% | 100.0% | 92 / 191 | (580) / (1103) / (1164) | 100.0% / 86.7% | 0.0 | 0.37 | 0.00 | 0.06 | 3.70 | 48 | ✓ |
| cf (K0 calculated field) | 5 | 400 | 80.0 | 100.0% | 70.9% | 151 / 201 | (566) / (1170) / (1228) | 100.0% / 68.5% | 0.0 | 0.66 | 0.11 | 0.17 | 1.65 | 279 | ✗ |
| cf (K0 calculated field) | 50 | 400 | 8.0 | 100.0% | 100.0% | 128 / 200 | 641 / 1179 / 1277 | 100.0% / 92.2% | 0.0 | 0.74 | 0.17 | 0.19 | 1.85 | 341 | ✓ |

---

## Deney 3: calculated field yoklama aralığı 1000 ms -> 100 ms (TB_QUEUE_CF_POLL_INTERVAL_MS), 20 cihaz

### Koşular

| yol | cihaz | hedef ileti/sn | cihaz başına | ham kayıt | türev kayıt | ham p50 / p99 (ms) | türev p50 / p95 / p99 (ms) | WS ham / türev | birikim (sn) | TB çekirdek | diğer çekirdek | üreteç çekirdek | CPU-ms/ileti | dışlanan | kaldırdı |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:--:|
| cf (K0 calculated field) | 20 | 50 | 2.5 | 100.0% | 100.0% | 96 / 169 | 202 / 275 / 339 | 100.0% / 100.0% | 0.0 | 0.47 | 0.00 | 0.03 | 9.36 | 11 | ✓ |
| cf (K0 calculated field) | 20 | 100 | 5.0 | 100.0% | 99.7% | 125 / 711 | 236 / 356 / 876 | 100.0% / 99.7% | 0.0 | 0.56 | 0.00 | 0.06 | 5.60 | 27 | ✓ |
| cf (K0 calculated field) | 20 | 200 | 10.0 | 100.0% | 99.7% | 146 / 200 | 255 / 332 / 384 | 100.0% / 99.7% | 0.0 | 0.63 | 0.00 | 0.11 | 3.15 | 86 | ✓ |
| cf (K0 calculated field) | 20 | 400 | 20.0 | 100.0% | 85.5% | 146 / 200 | (1001) / (3070) / (3650) | 97.2% / 82.0% | 0.0 | 0.93 | 0.22 | 0.22 | 2.31 | 486 | ✗ |
| cf (K0 calculated field) | 20 | 800 | 40.0 | 100.0% | 79.9% | 138 / 200 | (10838) / (28595) / (30230) | 100.0% / 78.1% | 44.6 | 0.98 | 0.03 | 0.37 | 1.22 | 10220 | ✗ |

Grafik: `e1-grafik.png`. Panolar: `ui-platform-izleme-ust.jpg`, `ui-platform-izleme-alt.jpg`, `ui-platform-alarmlar.jpg`.
