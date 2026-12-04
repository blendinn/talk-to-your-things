# ADR-0004: Yerel LLM ve ters vekil

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-04

## Bağlam
Doğal dil sorgu ve arama, kampüs verisini dışarı çıkarmadan çalışmalı ve platform yetkilerini aşmamalı.

## Karar
`ttyt-api` (FastAPI) ve Ollama yalnızca `127.0.0.1` dinler; nginx `/ai/` yolunu `ttyt-api`'ye iletir. Kullanıcının JWT'si ThingsBoard'a aynen geçer, modele verilmez. Araçlar salt okunurdur. Model ham sorgu yazmaz; şemayla doğrulanan araç argümanı ya da süzgeç üretir.

## Sonuçlar
- Kullanıcının göremediği varlık sonuçlarda çıkmaz.
- Yanıt süresi donanıma bağlıdır; ölçülen aramalar 5-26 sn.
- Bulut modeli yalnızca `LLM_PROVIDER` ile bilerek açılır.
