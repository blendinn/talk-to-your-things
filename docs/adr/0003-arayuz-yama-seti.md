# ADR-0003: Arayüz yama seti

- **Durum:** Kabul edildi
- **Tarih:** 2026-12-04

## Bağlam
Marka, giriş sayfası ve menü yalnızca ayarla değiştirilemiyor. `ui-ngx` kaynağını (yaklaşık 384 bin satır) depoya koymak bakımı zorlaştırır.

## Karar
Depoda yalnızca `ui/patches/` ve `ui/assets/` tutulur. `ui/build-ui.sh` kaynağı geçici dizine kopyalar, yamaları uygular, derler ve `conf/public/` katmanına kurar. Çekirdek JAR değişmez.

## Sonuçlar
- `ui/build-ui.sh --uninstall` ile özgün arayüze dönülür.
- 4.3 yama sürümü yükselince yamalar yeniden denenmeli.
