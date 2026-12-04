# Talk to Your Things — Özel Arayüz Paketi ve Yama Seti (Faz C1)

Bu klasör, ThingsBoard CE `4.3.1.9` (`ui-ngx`, Apache License 2.0) kaynağını depoya kopyalamadan kendi arayüz paketimizi üreten ve `/usr/share/thingsboard/conf/public/` katmanına kuran yama setini içerir. Çekirdek `thingsboard.jar` dosyasına dokunulmaz.

## Klasör Yapısı

| Dosya / Klasör | Açıklama |
|---|---|
| `build-ui.sh` | `/opt/tbsrc/thingsboard-4.3/ui-ngx` kaynağını geçici çalışma alanına alır, yamaları ve çevirileri uygular, Angular üretim derlemesi yapar ve `--install` ile `conf/public/` altına kurar. |
| `setup-node.sh` | Yalnızca resmi npm kayıt deposundan (`registry.npmjs.org`) Node.js 22, Yarn 1.22.22 ve yerel `Inter` / `Manrope` WOFF2 yazı tiplerini `/opt/tbsrc/` altına indirir. |
| `patches/01-brand-and-about.patch` | Ürün adı (`appTitle`, `platformName` → `Talk to Your Things`), sekme başlığı, pano alt bilgisi, kullanıcı menüsü ve Apache 2.0 atfı + `NOTICE` içeren **Hakkında** iletişim kutusu. |
| `patches/02-help-links-and-docs.patch` | `thingsboard.io/docs` yardım bağlantılarının ve ana sayfa belge kartlarının yerel Türkçe kullanım rehberine (`/ttyt-docs/` ve `/static/ttyt-docs/index.html`) yönlendirilmesi. |
| `patches/03-hide-unused-features.patch` | C2 envanteriyle doğrulanan kullanılmayan özelliklerin (OTA, sürüm kontrolü/git, mobil uygulama merkezi, ağ geçitleri, Edge, Trendz, IoT Hub ve `GEOFENCING`/`PROPAGATION` CF türleri) menü ve seçicilerden gizlenmesi; `AI models` ve `Bildirim merkezi` açık tutulur. |
| `patches/04-theme-login-sidebar.patch` | Özel renk paleti (Derin Arduvaz `#0F172A` + Okyanus Turkuazı `#0F766E`), yerel `Manrope` + `Inter` tipografisi, iki bölmeli giriş sayfası, yenilenmiş kenar çubuğu, tutarlı Material ikonları ve WCAG AA erişilebilir odak/kontrast kuralları. |
| `assets/` | Özgün SVG marka logoları (`logo_title_white.svg`, `logo_title_black.svg`, `logo_white.svg`, `small_logo_title_black.svg`, `favicon.svg`) ve `favicon.ico`. |
| `docs/index.html` | `/ttyt-docs/` ve `/static/ttyt-docs/index.html` adreslerinden sunulan statik Türkçe kullanım rehberi. |
| `results/` | Doğrulama ekran görüntüleri ve erişilebilirlik/metin denetim özeti. |

## Tasarım Sistemi ve Erişilebilir Kontrast (WCAG AA ≥ 4.5:1)

- **Renk Paleti:**
  - Koyu zemin / kenar çubuğu / üst çubuk: `#0F172A` → `#134E4A`
  - Birincil aksiyon rengi: `#0F766E` (`#FFFFFF` metinle kontrast **5.47:1**, hover `#115E59` ile **7.58:1**)
  - Açık yüzey ve arka plan: `#FFFFFF` kartlar / `#F1F5F9` sayfa zemini (`#0F172A` metinle kontrast **18.1:1**, `#475569` ikincil metinle **7.58:1**)
  - Kenar çubuğu metinleri: `#E2E8F0` pasif (**13.9:1**), `#FFFFFF` aktif (**18.1:1**), `#5EEAD4` aktif ikon (**12.8:1**)
- **Tipografi:** Dış ağ bağlantısı gerektirmeyen yerel değişken ağırlıklı `Manrope` (başlıklar) ve `Inter` (gövde, form ve `tabular-nums` sayısal tablolar), tam Türkçe (`latin-ext`) karakter desteğiyle.

## Kullanım (WSL, `root`)

```bash
bash ui/build-ui.sh              # Yalnızca derler (/opt/tbsrc/ui-build/work/target/generated-resources/public)
bash ui/build-ui.sh --install    # Derler, /usr/share/thingsboard/conf/public/ altına kurar ve servisi yeniden başlatır
bash ui/build-ui.sh --uninstall  # Katmanı kaldırır ve özgün 4.3 arayüzüne döner
```

Derlemesiz yedek (fallback) katman gerektiğinde `bash faz5/branding/install-branding.sh --fallback` kullanılabilir.

## Lisans ve Atıf

Değiştirilen tüm `ui-ngx` kaynak dosyalarında `SPDX-FileCopyrightText: Copyright The Thingsboard Authors` ve `SPDX-License-Identifier: Apache-2.0` başlıkları korunmuş, altlarına `"Talk to Your Things için değiştirildi."` notu eklenmiştir. Uygulama içindeki **Hakkında** iletişim kutusu ürünün **ThingsBoard CE 4.3 (Apache 2.0) tabanlı** olduğunu ve kök [`NOTICE`](../NOTICE) metnini açıkça gösterir.
