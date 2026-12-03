package com.ttyt.rule.notification;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

/**
 * Telegram Bot API'ye (sendMessage) minimum bağımlılıkla istek atan istemci. Rule engine'e bağlı değildir, bu yüzden
 * yerel bir sahte sunucuyla birim test edilebilir.
 *
 * Güvenlik: bot anahtarı URL yolunda taşınır (Telegram'ın biçimi). Hata iletilerinden ve sonuç nesnesinden anahtar çıkarılır.
 */
public final class TelegramClient {

    /** Telegram'ın tek ileti için üst sınırı. */
    public static final int MAX_TEXT = 4096;

    /** Gönderim sonucu. {@code ok=false} ise {@code error} doludur. */
    public record Result(boolean ok, int httpStatus, Long messageId, String error, Integer retryAfterSec) {
    }

    private static final ObjectMapper MAPPER = new ObjectMapper();

    private final String baseUrl;
    private final Duration timeout;
    private final HttpClient http;

    public TelegramClient(String apiBaseUrl, int timeoutMs) {
        if (apiBaseUrl == null || apiBaseUrl.isBlank()) {
            throw new IllegalArgumentException("apiBaseUrl boş olamaz");
        }
        String trimmed = apiBaseUrl.trim().replaceAll("/+$", "");
        URI uri = URI.create(trimmed);
        String scheme = uri.getScheme();
        if (uri.getHost() == null || scheme == null || !(scheme.equals("http") || scheme.equals("https"))) {
            throw new IllegalArgumentException("apiBaseUrl http(s) olmalı: " + trimmed);
        }
        if (timeoutMs <= 0) {
            throw new IllegalArgumentException("timeoutMs > 0 olmalı");
        }
        this.baseUrl = trimmed;
        this.timeout = Duration.ofMillis(timeoutMs);
        this.http = HttpClient.newBuilder().connectTimeout(this.timeout).build();
    }

    public Result send(String botToken, String chatId, String text, String parseMode, boolean silent) {
        ObjectNode body = MAPPER.createObjectNode();
        body.put("chat_id", chatId);
        body.put("text", truncate(text));
        if (parseMode != null && !parseMode.isBlank()) {
            body.put("parse_mode", parseMode);
        }
        if (silent) {
            body.put("disable_notification", true);
        }
        HttpRequest request = HttpRequest.newBuilder(URI.create(baseUrl + "/bot" + botToken + "/sendMessage"))
                .timeout(timeout)
                .header("Content-Type", "application/json; charset=utf-8")
                .POST(HttpRequest.BodyPublishers.ofString(body.toString(), StandardCharsets.UTF_8))
                .build();
        try {
            HttpResponse<String> response = http.send(request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            return parse(response.statusCode(), response.body(), botToken);
        } catch (HttpTimeoutException e) {
            return new Result(false, 0, null, "zaman aşımı (" + timeout.toMillis() + " ms)", null);
        } catch (IOException e) {
            return new Result(false, 0, null, "bağlantı hatası: " + redact(e.getClass().getSimpleName() + " " + e.getMessage(), botToken), null);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return new Result(false, 0, null, "istek kesildi", null);
        }
    }

    static Result parse(int status, String responseBody, String botToken) {
        JsonNode json = null;
        try {
            json = responseBody == null || responseBody.isBlank() ? null : MAPPER.readTree(responseBody);
        } catch (IOException ignored) {
            // JSON olmayan yanıt: aşağıda HTTP durumuna göre hata üretilir
        }
        boolean ok = json != null && json.path("ok").asBoolean(false);
        if (ok && status / 100 == 2) {
            JsonNode id = json.path("result").path("message_id");
            return new Result(true, status, id.isNumber() ? id.asLong() : null, null, null);
        }
        String description = json == null ? "" : json.path("description").asText("");
        JsonNode retry = json == null ? null : json.path("parameters").path("retry_after");
        Integer retryAfter = retry != null && retry.isNumber() ? retry.asInt() : null;
        String error = description.isBlank() ? "HTTP " + status : redact(description, botToken);
        return new Result(false, status, null, error, retryAfter);
    }

    static String truncate(String text) {
        if (text == null) {
            return "";
        }
        if (text.length() <= MAX_TEXT) {
            return text;
        }
        return text.substring(0, MAX_TEXT - 1) + "…";
    }

    static String redact(String message, String botToken) {
        if (message == null) {
            return "";
        }
        return botToken == null || botToken.isEmpty() ? message : message.replace(botToken, "***");
    }
}
