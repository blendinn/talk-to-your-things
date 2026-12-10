# Talk to Your Things — Doğal Dilde Konuşulan IoT Platformu

Cihazlarınızla Türkçe konuşabildiğiniz bir akıllı kampüs IoT platformu (AGÜ bitirme projesi). Açık kaynaklı bir IoT tabanına (ThingsBoard CE 4.3) çekirdeği değiştirmeden şunları ekler:

- **Sor / Ara:** panodan doğal dilde soru sorma (salt okunur) ve varlık arama, yerel yapay zekâ ile (Ollama, yoksa Gemini).
- **Anomali tespiti:** mevsimselliği hesaba katan kendi Java kural düğümümüz; alarmlara yapay zekâ açıklaması ve Telegram bildirimi.
- **Akıllı kampüs:** çok cihazlı panolar, haftalık rapor ve platformun kendini izlemesi.
- **Türkçe arayüz** ve proje markası.

Veriler sentetiktir. Ölçümler, mimari ve sınırlar: [bitirme raporu](docs/bitirme-raporu.md).

## Hızlı Başlangıç

WSL içinde, depo kökünde:

```bash
bash ui/build-ui.sh --install   # arayüz paketi
python3 provision.py            # panolar
make verify                     # derleme ve testler
```

Adres: `http://localhost/` · Kullanım rehberi: `http://localhost/ttyt-docs/`

## Klasörler

| Klasör | İçerik |
|---|---|
| [`ttyt-api/`](ttyt-api/) | Yapay zekâ servisi (FastAPI) |
| [`anomali-dugumu/`](anomali-dugumu/) | Anomali tespit kural düğümü (Java) |
| [`telegram-dugumu/`](telegram-dugumu/) | Telegram bildirim kural düğümü (Java) |
| [`kampus/`](kampus/) | Kampüs kurulumu, simülatör, panolar |
| [`izleme/`](izleme/) | Platform izleme |
| [`ui/`](ui/) | Arayüz yamaları, marka, Türkçe çeviri |
| [`ops/`](ops/) | Servis birimleri, ters vekil, ortam değişkenleri |
| [`docs/`](docs/) | Bitirme raporu, mimari kararlar, demo betiği |
| [`arsiv/`](arsiv/) | Deneyler, ölçüm sonuçları, notlar |

## Lisans ve Atıf

Kendi kodumuz [Apache 2.0](LICENSE) lisanslıdır. Bu ürün ThingsBoard CE 4.3 (Apache 2.0) tabanlıdır; telif ve atıf metni [`NOTICE`](NOTICE) dosyasındadır.
