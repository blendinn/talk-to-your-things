# `telegram` kural düğümü — Talk to Your Things (Faz 5)

ThingsBoard CE 4.3 çekirdeğindeki bildirim kanalları (WEB, EMAIL, SMS, SLACK, MICROSOFT_TEAMS, MOBILE_APP) arasında Telegram yok. Bu düğüm (`com.ttyt.rule.notification.TelegramNode`, `EXTERNAL`), kural zincirinden Telegram Bot API'ye (`sendMessage`) ileti gönderir. Çekirdeğe dokunmaz: JAR `extensions/` klasörüne konur ve `/etc/thingsboard/conf/thingsboard.conf` içindeki `PLUGINS_SCAN_PACKAGES` (`com.ttyt` dahil) üzerinden yüklenir. Kendi kodumuz Apache License 2.0 ile lisanslıdır.

## Yapılandırma (düğümün JSON editöründe; arayüzde özel form yok)

| Alan | Varsayılan | Anlamı |
|---|---|---|
| `botToken` | `""` | @BotFather'dan alınan bot anahtarı (`123456:ABC...`). Doluysa **kural zinciri JSON'unda düz metin olarak durur**; **boş bırakılırsa `TTYT_TELEGRAM_BOT_TOKEN` ortam değişkeni kullanılır (önerilen)**. Bkz. "Gizli bilgiler". |
| `chatId` | `""` | Sayısal sohbet kimliği, `@kanal_adi` ya da şablon (`${metaVeri}` / `$[veriAnahtarı]`) |
| `messageTemplate` | `${deviceName}: $[temperature]` | İleti metni; `${metaVeri}` ve `$[mesajVerisi]` yer tutucuları |
| `parseMode` | `""` | `""` (düz metin), `HTML` ya da `MarkdownV2` |
| `silent` | `false` | `true`: bildirim sesi çıkarmaz |
| `apiBaseUrl` | `https://api.telegram.org` | Test için sahte sunucuya yönlendirilebilir |
| `timeoutMs` | `10000` | İstek zaman aşımı |
| `maxMessagesPerMinute` | `20` | Düğüm başına dakikalık sınır (0 = sınırsız); aşan iletiler `Failure` ilişkisine gider |

**Çıkışlar:** `Success` / `Failure`. Mesaj gövdesi değişmez; sonuç metadata'ya yazılır: `telegramStatus` (`sent`/`failed`), `telegramMessageId`,
`telegramHttpStatus`, `telegramError`, `telegramRetryAfter`. Telegram ileti başına 4096 karakter kabul eder; fazlası kırpılır (`…`).

## Derleme, test, kurulum (WSL, root)

```bash
bash build-offline.sh     # derle + 19 birim test + JAR (Maven gerekmez)
bash deploy.sh            # extensions/'a kopyala, servisi yeniden başlat, component_descriptor'ı doğrula
bash ../../kampus/wsl-run.sh ../telegram_e2e.py     # platformda uçtan uca (sahte Telegram sunucusu): 5 sınama
```

## Gizli bilgiler (bot anahtarı)

Anahtarın bulunma sırası (`BotTokenResolver`): **önce düğüm yapılandırmasındaki `botToken`, boşsa `TTYT_TELEGRAM_BOT_TOKEN` ortam değişkeni.** İkisi de boşsa düğüm başlatılamaz (`botToken boş olamaz...`). Böylece anahtar kural zinciri JSON'una (tenant yöneticileri görür, dışa aktarımda çıkar) yazılmaz.

```bash
# WSL, root. Anahtarı kendiniz yazın; repoya ve günlüğe girmez.
install -d /etc/systemd/system/thingsboard.service.d
install -m 644 ops/thingsboard-secrets.dropin.conf /etc/systemd/system/thingsboard.service.d/ttyt-secrets.conf
install -m 600 -o root -g root /dev/null /etc/thingsboard/ttyt-secrets.env
nano /etc/thingsboard/ttyt-secrets.env      # tek satır: TTYT_TELEGRAM_BOT_TOKEN=123456:ABC...
systemctl daemon-reload && flock /tmp/ttyt-tb.lock systemctl restart thingsboard
```

Sonra düğümün JSON'unda `"botToken": ""` bırakın. `ttyt-api` aynı değişkeni `/etc/ttyt-api.env` dosyasından okur (şablon: `ttyt-api/.env.example`).
Uçtan uca sınama: `telegram_e2e.py --env-token` (süreçteki değişken betikteki sahte sınama anahtarına eşit olmalı).

Gerçek bot için: @BotFather ile bot oluşturun, anahtarı ortam değişkenine, sohbet kimliğini düğüme girin. **Bu projede gerçek Telegram'a gönderim denenmedi**
(bot anahtarı yoktu); sahte sunucuyla sınandı.

## Sınırlamalar

- Bot anahtarı `botToken` alanına yazılırsa kural zincirinin JSON'unda düz metin kalır (tenant yöneticileri görür, dışa aktarımda çıkar); alanı boş bırakıp
  `TTYT_TELEGRAM_BOT_TOKEN` ortam değişkenini kullanın. Ortam değişkeni servisin yeniden başlatılmasıyla okunur; değerini değiştirince `thingsboard` yeniden başlatılmalı.
- Hız sınırı düğüm örneğine özel ve bellekte; servis yeniden başlayınca sıfırlanır. Telegram'ın kendi sınırı (sohbet başına ~1 ileti/sn, gruplarda dakikada ~20) ayrıca geçerli.
- Mesajlar yeniden denenmez (`Failure` ilişkisi başka bir düğüme bağlanıp elle yönetilebilir; e2e sınamasında `fallback` düğümü böyle).
- `TbContext` sahteleme (Mockito) çevrimdışı yok; düğüm sınıfı yalnızca platformda sınandı, HTTP mantığı (`TelegramClient`) birim testli.
- Maven ile derlenmedi (ThingsBoard'un Maven sunucusu erişilemezdi); doğrulanmış yol `build-offline.sh`.
