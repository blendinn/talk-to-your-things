package com.ttyt.rule.notification;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Telegram Bot API'yi taklit eden süreç içi sunucuyla istemci davranışı. */
class TelegramClientTest {

    private static final String TOKEN = "123456:TEST-SECRET-TOKEN-abcdefghijklmnopqrstuv";
    private static final ObjectMapper MAPPER = new ObjectMapper();

    private HttpServer server;
    private String base;
    private final AtomicReference<String> path = new AtomicReference<>();
    private final AtomicReference<String> contentType = new AtomicReference<>();
    private final AtomicReference<JsonNode> body = new AtomicReference<>();

    private volatile int status = 200;
    private volatile String reply = "{\"ok\":true,\"result\":{\"message_id\":42}}";
    private volatile long delayMs = 0;

    @BeforeEach
    void start() throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/", exchange -> {
            path.set(exchange.getRequestURI().getPath());
            contentType.set(exchange.getRequestHeaders().getFirst("Content-Type"));
            body.set(MAPPER.readTree(exchange.getRequestBody().readAllBytes()));
            if (delayMs > 0) {
                try {
                    Thread.sleep(delayMs);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }
            byte[] out = reply.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().add("Content-Type", "application/json");
            exchange.sendResponseHeaders(status, out.length);
            exchange.getResponseBody().write(out);
            exchange.close();
        });
        server.start();
        base = "http://127.0.0.1:" + server.getAddress().getPort();
    }

    @AfterEach
    void stop() {
        server.stop(0);
    }

    @Test
    void successSendsExpectedRequestAndReturnsMessageId() {
        TelegramClient.Result r = new TelegramClient(base, 3000).send(TOKEN, "-1001234", "Merhaba Ş ğ ü", "HTML", true);
        assertTrue(r.ok());
        assertEquals(42L, r.messageId());
        assertEquals(200, r.httpStatus());
        assertNull(r.error());
        assertEquals("/bot" + TOKEN + "/sendMessage", path.get());
        assertTrue(contentType.get().startsWith("application/json"));
        assertEquals("-1001234", body.get().get("chat_id").asText());
        assertEquals("Merhaba Ş ğ ü", body.get().get("text").asText());
        assertEquals("HTML", body.get().get("parse_mode").asText());
        assertTrue(body.get().get("disable_notification").asBoolean());
    }

    @Test
    void optionalFieldsAreOmittedByDefault() {
        new TelegramClient(base, 3000).send(TOKEN, "@kanal", "x", "", false);
        assertFalse(body.get().has("parse_mode"));
        assertFalse(body.get().has("disable_notification"));
    }

    @Test
    void apiErrorSurfacesDescriptionWithoutToken() {
        status = 400;
        reply = "{\"ok\":false,\"error_code\":400,\"description\":\"Bad Request: chat not found " + TOKEN + "\"}";
        TelegramClient.Result r = new TelegramClient(base, 3000).send(TOKEN, "yok", "x", "", false);
        assertFalse(r.ok());
        assertEquals(400, r.httpStatus());
        assertTrue(r.error().contains("chat not found"));
        assertFalse(r.error().contains(TOKEN), "bot anahtarı hata iletisine sızmamalı");
        assertNull(r.retryAfterSec());
    }

    @Test
    void rateLimitReplyCarriesRetryAfter() {
        status = 429;
        reply = "{\"ok\":false,\"error_code\":429,\"description\":\"Too Many Requests: retry after 5\",\"parameters\":{\"retry_after\":5}}";
        TelegramClient.Result r = new TelegramClient(base, 3000).send(TOKEN, "1", "x", "", false);
        assertFalse(r.ok());
        assertEquals(429, r.httpStatus());
        assertEquals(5, r.retryAfterSec());
    }

    @Test
    void nonJsonErrorFallsBackToHttpStatus() {
        status = 502;
        reply = "<html>Bad Gateway</html>";
        TelegramClient.Result r = new TelegramClient(base, 3000).send(TOKEN, "1", "x", "", false);
        assertFalse(r.ok());
        assertEquals("HTTP 502", r.error());
    }

    @Test
    void okFalseWithHttp200IsStillAFailure() {
        reply = "{\"ok\":false,\"description\":\"garip\"}";
        TelegramClient.Result r = new TelegramClient(base, 3000).send(TOKEN, "1", "x", "", false);
        assertFalse(r.ok());
        assertEquals("garip", r.error());
    }

    @Test
    void slowServerTimesOut() {
        delayMs = 1500;
        TelegramClient.Result r = new TelegramClient(base, 300).send(TOKEN, "1", "x", "", false);
        assertFalse(r.ok());
        assertTrue(r.error().startsWith("zaman aşımı"), r.error());
    }

    @Test
    void connectionRefusedIsReportedWithoutToken() throws IOException {
        int port = server.getAddress().getPort();
        server.stop(0);
        TelegramClient.Result r = new TelegramClient("http://127.0.0.1:" + port, 1000).send(TOKEN, "1", "x", "", false);
        assertFalse(r.ok());
        assertNotNull(r.error());
        assertFalse(r.error().contains(TOKEN));
        // @AfterEach ikinci stop(0) çağrısı zararsızdır
    }

    @Test
    void longTextIsTruncatedToTelegramLimit() {
        new TelegramClient(base, 3000).send(TOKEN, "1", "a".repeat(5000), "", false);
        String sent = body.get().get("text").asText();
        assertEquals(TelegramClient.MAX_TEXT, sent.length());
        assertTrue(sent.endsWith("…"));
    }

    @Test
    void invalidBaseUrlIsRejected() {
        assertThrows(IllegalArgumentException.class, () -> new TelegramClient("", 1000));
        assertThrows(IllegalArgumentException.class, () -> new TelegramClient("ftp://example.com", 1000));
        assertThrows(IllegalArgumentException.class, () -> new TelegramClient("not a url", 1000));
        assertThrows(IllegalArgumentException.class, () -> new TelegramClient(base, 0));
    }

    @Test
    void trailingSlashInBaseUrlIsTolerated() {
        TelegramClient.Result r = new TelegramClient(base + "//", 3000).send(TOKEN, "1", "x", "", false);
        assertTrue(r.ok());
        assertEquals("/bot" + TOKEN + "/sendMessage", path.get());
    }
}
