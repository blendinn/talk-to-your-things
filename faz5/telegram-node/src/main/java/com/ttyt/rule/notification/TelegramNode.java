package com.ttyt.rule.notification;

import com.google.common.util.concurrent.FutureCallback;
import com.google.common.util.concurrent.Futures;
import com.google.common.util.concurrent.MoreExecutors;
import org.thingsboard.rule.engine.api.RuleNode;
import org.thingsboard.rule.engine.api.TbContext;
import org.thingsboard.rule.engine.api.TbNode;
import org.thingsboard.rule.engine.api.TbNodeConfiguration;
import org.thingsboard.rule.engine.api.TbNodeException;
import org.thingsboard.rule.engine.api.util.TbNodeUtils;
import org.thingsboard.server.common.data.plugin.ComponentType;
import org.thingsboard.server.common.msg.TbMsg;
import org.thingsboard.server.common.msg.TbMsgMetaData;

/**
 * Capstone Faz 5: kural zincirinden Telegram'a ileti gönderir (ThingsBoard çekirdeğindeki bildirim kanalları arasında Telegram yok).
 *
 * Alarm ya da telemetri mesajından şablonla metin üretir, Bot API'ye (sendMessage) zaman uyumsuz yollar. Başarıda "Success",
 * hatada ya da düğüm içi hız sınırı aşılınca "Failure" ilişkisine geçer. Mesaj gövdesi değişmez; sonuç metadata'ya yazılır:
 * telegramStatus (sent|failed), telegramMessageId, telegramHttpStatus, telegramError, telegramRetryAfter.
 *
 * Sınırlamalar: botToken yapılandırmada doluysa kural zinciri JSON'unda düz metindir (boş bırakılıp TTYT_TELEGRAM_BOT_TOKEN
 * ortam değişkeniyle verilebilir, bkz. BotTokenResolver); hız sınırı düğüm örneğine özeldir (bellekte, yeniden başlayınca sıfırlanır);
 * gerçek Telegram'a gönderim yalnızca kullanıcının bot anahtarıyla denenebilir (burada yerel sahte sunucuyla sınandı).
 */
@RuleNode(
        type = ComponentType.EXTERNAL,
        name = "telegram",
        configClazz = TelegramNodeConfiguration.class,
        nodeDescription = "Telegram sohbetine ileti gönderir (Bot API sendMessage).",
        nodeDetails = "<code>messageTemplate</code> içinde <code>${metaVeri}</code> ve <code>$[veriAnahtarı]</code> kullanılabilir; "
                + "<code>chatId</code> da şablon olabilir. Sonuç metadata'ya yazılır (<code>telegramStatus</code>, <code>telegramMessageId</code>, "
                + "<code>telegramError</code>). Çıkışlar: <b>Success</b>, <b>Failure</b> (API hatası, zaman aşımı, dakikalık sınır)."
)
public class TelegramNode implements TbNode {

    private TelegramNodeConfiguration config;
    private TelegramClient client;
    private MessageRateLimiter limiter;
    /** Yapılandırmadaki ya da TTYT_TELEGRAM_BOT_TOKEN ortam değişkenindeki anahtar (günlüğe ve iletiye yazılmaz). */
    private String botToken;

    @Override
    public void init(TbContext ctx, TbNodeConfiguration configuration) throws TbNodeException {
        config = TbNodeUtils.convert(configuration, TelegramNodeConfiguration.class);
        botToken = BotTokenResolver.resolve(config.getBotToken());
        if (botToken.isBlank() || botToken.chars().anyMatch(Character::isWhitespace)) {
            throw new TbNodeException("botToken boş olamaz ve boşluk içeremez (yapılandırmada boşsa "
                    + BotTokenResolver.ENV_NAME + " ortam değişkeni aranır)", true);
        }
        if (config.getChatId() == null || config.getChatId().isBlank()) {
            throw new TbNodeException("chatId boş olamaz", true);
        }
        String pm = config.getParseMode() == null ? "" : config.getParseMode();
        if (!pm.isEmpty() && !pm.equals("HTML") && !pm.equals("MarkdownV2")) {
            throw new TbNodeException("parseMode '', 'HTML' ya da 'MarkdownV2' olmalı", true);
        }
        try {
            client = new TelegramClient(config.getApiBaseUrl(), config.getTimeoutMs());
        } catch (IllegalArgumentException e) {
            throw new TbNodeException("Geçersiz yapılandırma: " + e.getMessage(), true);
        }
        limiter = new MessageRateLimiter(config.getMaxMessagesPerMinute());
    }

    @Override
    public void onMsg(TbContext ctx, TbMsg msg) {
        String chatId = TbNodeUtils.processPattern(config.getChatId(), msg).trim();
        String text = TbNodeUtils.processPattern(config.getMessageTemplate(), msg);
        if (chatId.isEmpty()) {
            fail(ctx, msg, "chatId şablonu boş sonuç verdi", 0, null);
            return;
        }
        if (!limiter.tryAcquire(System.currentTimeMillis())) {
            fail(ctx, msg, "dakikadaki ileti sınırı aşıldı (" + limiter.getMaxPerMinute() + ")", 0, null);
            return;
        }
        final String token = botToken;
        Futures.addCallback(
                ctx.getExternalCallExecutor().executeAsync(
                        () -> client.send(token, chatId, text, config.getParseMode(), config.isSilent())),
                new FutureCallback<>() {
                    @Override
                    public void onSuccess(TelegramClient.Result result) {
                        if (result != null && result.ok()) {
                            TbMsgMetaData md = msg.getMetaData().copy();
                            md.putValue("telegramStatus", "sent");
                            md.putValue("telegramHttpStatus", String.valueOf(result.httpStatus()));
                            if (result.messageId() != null) {
                                md.putValue("telegramMessageId", String.valueOf(result.messageId()));
                            }
                            ctx.tellSuccess(msg.transform().metaData(md).build());
                        } else if (result != null) {
                            fail(ctx, msg, result.error(), result.httpStatus(), result.retryAfterSec());
                        } else {
                            fail(ctx, msg, "boş sonuç", 0, null);
                        }
                    }

                    @Override
                    public void onFailure(Throwable t) {
                        fail(ctx, msg, TelegramClient.redact(String.valueOf(t.getMessage()), token), 0, null);
                    }
                },
                MoreExecutors.directExecutor());
    }

    private void fail(TbContext ctx, TbMsg msg, String error, int httpStatus, Integer retryAfter) {
        TbMsgMetaData md = msg.getMetaData().copy();
        md.putValue("telegramStatus", "failed");
        md.putValue("telegramError", error);
        if (httpStatus > 0) {
            md.putValue("telegramHttpStatus", String.valueOf(httpStatus));
        }
        if (retryAfter != null) {
            md.putValue("telegramRetryAfter", String.valueOf(retryAfter));
        }
        ctx.tellFailure(msg.transform().metaData(md).build(), new RuntimeException(error));
    }

    @Override
    public void destroy() {
        client = null;
        botToken = null;
    }
}
