package com.ttyt.rule.notification;

import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Görev E2: bot anahtarı önce yapılandırmadan, boşsa TTYT_TELEGRAM_BOT_TOKEN ortam değişkeninden gelir. */
class BotTokenResolverTest {

    private static final String CONFIG_TOKEN = "111111:CONFIG-TOKEN-not-a-real-bot";
    private static final String ENV_TOKEN = "222222:ENV-TOKEN-not-a-real-bot";

    private HttpServer server;
    private String base;
    private final AtomicReference<String> path = new AtomicReference<>();

    @BeforeEach
    void start() throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/", exchange -> {
            path.set(exchange.getRequestURI().getPath());
            exchange.getRequestBody().readAllBytes();
            byte[] out = "{\"ok\":true,\"result\":{\"message_id\":7}}".getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().add("Content-Type", "application/json");
            exchange.sendResponseHeaders(200, out.length);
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

    private static java.util.function.Function<String, String> env(String value) {
        Map<String, String> m = value == null ? Map.of() : Map.of(BotTokenResolver.ENV_NAME, value);
        return m::get;
    }

    @Test
    void emptyConfigAndFilledEnvSendsRequestWithEnvToken() {
        String token = BotTokenResolver.resolve("", env(ENV_TOKEN));
        assertEquals(ENV_TOKEN, token);

        TelegramClient.Result r = new TelegramClient(base, 3000).send(token, "-100", "merhaba", "", false);

        assertTrue(r.ok());
        assertEquals("/bot" + ENV_TOKEN + "/sendMessage", path.get());
    }

    @Test
    void configTokenWinsOverEnvAndGoesInRequest() {
        String token = BotTokenResolver.resolve(CONFIG_TOKEN, env(ENV_TOKEN));
        assertEquals(CONFIG_TOKEN, token);

        new TelegramClient(base, 3000).send(token, "-100", "merhaba", "", false);

        assertEquals("/bot" + CONFIG_TOKEN + "/sendMessage", path.get());
    }

    @Test
    void blankOrNullConfigFallsBackToEnv() {
        assertEquals(ENV_TOKEN, BotTokenResolver.resolve(null, env(ENV_TOKEN)));
        assertEquals(ENV_TOKEN, BotTokenResolver.resolve("   ", env(ENV_TOKEN)));
    }

    @Test
    void envValueIsStrippedOfTrailingNewline() {
        assertEquals(ENV_TOKEN, BotTokenResolver.resolve("", env(ENV_TOKEN + "\r\n")));
    }

    @Test
    void neitherConfigNorEnvGivesEmptyToken() {
        assertEquals("", BotTokenResolver.resolve("", env(null)));
        assertEquals("", BotTokenResolver.resolve(null, env("  ")));
        assertEquals("", BotTokenResolver.resolve("", null));
    }
}
