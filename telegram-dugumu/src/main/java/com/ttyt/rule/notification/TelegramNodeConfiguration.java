package com.ttyt.rule.notification;

import lombok.Data;
import org.thingsboard.rule.engine.api.NodeConfiguration;

/**
 * "telegram" düğümünün yapılandırması. Arayüzde özel form olmadığı için JSON editöründe düzenlenir.
 * Not: botToken doluysa kural zincirinin JSON'unda düz metin olarak durur (tenant yöneticileri görür, dışa aktarımda da çıkar).
 * Boş bırakılırsa TTYT_TELEGRAM_BOT_TOKEN ortam değişkeni kullanılır (önerilen yol).
 */
@Data
public class TelegramNodeConfiguration implements NodeConfiguration<TelegramNodeConfiguration> {

    /** @BotFather'dan alınan bot anahtarı ("123456:ABC..."). Boşsa TTYT_TELEGRAM_BOT_TOKEN ortam değişkenine bakılır. */
    private String botToken = "";
    /** Hedef sohbet: sayısal kimlik, "@kanal_adi" ya da şablon (${metaVeri} / $[veriAnahtarı]). */
    private String chatId = "";
    /** İleti şablonu: ${metaVeriAnahtarı} ve $[mesajVerisiAnahtarı] yer tutucuları kullanılabilir. */
    private String messageTemplate = "${deviceName}: $[temperature]";
    /** "" (düz metin), "HTML" ya da "MarkdownV2". */
    private String parseMode = "";
    /** true: sessiz bildirim (ses çıkarmaz). */
    private boolean silent = false;
    /** Telegram API adresi; test için sahte sunucuya yönlendirilebilir. */
    private String apiBaseUrl = "https://api.telegram.org";
    /** İstek zaman aşımı (ms). */
    private int timeoutMs = 10000;
    /** Düğüm başına dakikada en çok ileti (0 = sınırsız). Aşan iletiler "Failure" ilişkisine gider. */
    private int maxMessagesPerMinute = 20;

    @Override
    public TelegramNodeConfiguration defaultConfiguration() {
        return new TelegramNodeConfiguration();
    }
}
