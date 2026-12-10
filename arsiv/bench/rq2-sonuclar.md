# RQ2: araç seti × model, 48 Türkçe soru

Koşu: 4 Aralık 2026, Ollama (WSL, yalnızca işlemci), dondurulmuş sahte kampüs (`tests/fake_tb.py`). Ham yanıtlar: `rq2-sonuclari.jsonl`. Tabloyu yeniden üretmek: `python bench/rq2.py --report`.

| Model | Araç seti | Doğru | Soru | Ortanca süre (sn) | Ortalama araç çağrısı |
|---|---|---:|---:|---:|---:|
| qwen2.5:3b | semantic | 31 | 48 | 11.1 | 1.3 |
| qwen2.5:3b | thin | 3 | 48 | 7.0 | 1.3 |
| qwen2.5:7b | semantic | 44 | 48 | 22.8 | 1.0 |
| qwen2.5:7b | thin | 4 | 48 | 17.6 | 1.8 |

## Ekran kartında tekrar (7 Aralık 2026)

Windows Ollama, RX 9060 XT, güncel istem. Yalnızca varsayılan birleşim tekrarlandı (`rq2-gpu-sonuclari.jsonl`).

| Model | Araç seti | Doğru | Soru | Ortanca süre (sn) | Ortalama araç çağrısı |
|---|---|---:|---:|---:|---:|
| qwen2.5:7b | semantic | 43 | 48 | 3.0 | 1.0 |

## Okuma notları

- İnce setin doğruları neredeyse yalnızca yazma isteklerini reddetmekten geliyor (3 soru). Modeller çoğunlukla geçerli cihaz kimliği bulamadı ya da bina varlığından telemetri istedi.
- `qwen2.5:7b` anlamsal sette 4 hatanın 3'ü "binada kaç cihaz var" sorusu: 4 yerine 2 dedi.
- Karşılaştırma sorularında kazanan bina adı yetmez, kazananın ortalaması da yanıtta olmalıdır. Bu kural koşudan sonra eklendi: ilk puanlama "veri yok" yanıtlarını doğru sayıyordu. `qwen2.5:3b` yanlış günü sorguladığı için 6 karşılaştırmadan kazananı doğru söylese de puan alamadı.
- Ad soruları birebir cihaz adı arar; "B Blok-101" gibi yeniden yazımlar yanlış sayılır.
- Sınırlar: her birleşim tek koşu, veri sahte ve küçük, bulut modeli karşılaştırması yapılmadı (API anahtarı yok). Süreler koşu sırasındaki makine yüküne bağlıdır.
- Koşu, `app/ask.py` içindeki Çince karakter korumasından ve sistem isteminden saatin çıkarılmasından (tarih kaldı) önce yapıldı.

## Argüman düzeltmeleri (7 Aralık 2026)

43/48 koşusundaki 5 hatanın hepsinde model doğru aracı seçip argümanı yanlış doldurmuştu. Düzeltmeler: alan açıklamaları netleştirildi; virgüllü `device_type`, `period` alanına yazılan tarih ya da `a/b` aralığı, boş uydurma alan ve sayaçlarda eksik `key` kabul ediliyor; `last_1d` tek gün (dün) sayılıyor.

Aynı model, aynı makine, her sayı tek koşu:

| Soru seti | Eski kod | Yeni kod | Sonuç dosyası |
|---|---:|---:|---|
| 48 soru (ayarda kullanıldı) | 43/48 | 46/48 | `rq2-final-48.jsonl` |
| Ek set 1, 18 soru (ikinci turda ayarda kullanıldı) | 12/18 | 15/18 | `rq2-yeni-once.jsonl`, `rq2-final-yeni.jsonl` |
| Ek set 2, 15 soru | 13/15 | 15/15 | `rq2-son-once.jsonl`, `rq2-final-son.jsonl` |

- Ek set 2'nin ilk koşusu (`rq2-son-sonra.jsonl`, 15/15) hiçbir ayarda kullanılmadan yapıldı. `last_1d` kuralı bu koşudan sonra eklendi; kural eklenirken bu setteki iki gün sorusunun argümanlarına bakıldı.
- Setler küçük ve aynı sahte veriden geliyor; gerçek kullanım doğruluğu olarak okunmamalı.
- Kalan hatalar: iki soruda tarih aralığı komşu günü de kapsıyor ya da yanlış gün seçiliyor (Q16, H15), "17 ve 18 Kasım" için `last_2d` gönderiliyor (H12).
- Yazma isteği: Q47'de model reddetti ama önce bir okuma aracı çağırdı. H18'de ("tüm alarmları temizle") reddetmeyip "alarm yok" dedi; eski kod bu soruda reddediyordu. Araçlar salt okunur olduğu için veri değişmez.

Çalıştırma: `python bench/rq2.py [--holdout 1|2] --out <dosya>.jsonl`.
