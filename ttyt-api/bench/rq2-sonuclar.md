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
