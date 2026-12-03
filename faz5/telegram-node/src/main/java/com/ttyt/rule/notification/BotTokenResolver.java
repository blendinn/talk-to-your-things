package com.ttyt.rule.notification;

import java.util.function.Function;

/**
 * Telegram bot anahtarının nereden okunacağına karar verir (Görev E2: gizli bilgiler).
 *
 * Bulunma sırası: önce düğüm yapılandırmasındaki {@code botToken}; boşsa {@code TTYT_TELEGRAM_BOT_TOKEN} ortam değişkeni.
 * Böylece anahtar kural zinciri JSON'una (tenant yöneticileri görür, dışa aktarımda çıkar) yazılmak zorunda kalmaz;
 * ThingsBoard sürecine {@code EnvironmentFile} ile (kip 600, depoya girmez) verilir.
 *
 * Rule engine sınıflarına bağlı değildir, bu yüzden saf Java birim testiyle sınanır.
 */
public final class BotTokenResolver {

    /** Yapılandırmadaki anahtar boşken aranan ortam değişkeni. */
    public static final String ENV_NAME = "TTYT_TELEGRAM_BOT_TOKEN";

    private BotTokenResolver() {
    }

    /** Sistem ortam değişkenlerini kullanır. */
    public static String resolve(String configured) {
        return resolve(configured, System::getenv);
    }

    /**
     * @param configured düğüm yapılandırmasındaki {@code botToken} (boş olabilir)
     * @param env        ortam değişkeni okuyucusu (testte sahtesi verilir)
     * @return kullanılacak anahtar; hiçbiri yoksa boş metin (çağıran doğrular)
     */
    public static String resolve(String configured, Function<String, String> env) {
        if (configured != null && !configured.isBlank()) {
            return configured;
        }
        String fromEnv = env == null ? null : env.apply(ENV_NAME);
        // ortam dosyalarında sona kalan satır sonu / boşluk anahtarı bozmasın
        return fromEnv == null ? "" : fromEnv.strip();
    }
}
