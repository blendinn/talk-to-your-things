package com.ttyt.rule.notification;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.google.common.util.concurrent.Futures;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.thingsboard.common.util.ListeningExecutor;
import org.thingsboard.rule.engine.api.TbContext;
import org.thingsboard.rule.engine.api.TbNodeConfiguration;
import org.thingsboard.rule.engine.api.TbNodeException;
import org.thingsboard.server.common.data.id.DeviceId;
import org.thingsboard.server.common.data.msg.TbMsgType;
import org.thingsboard.server.common.msg.TbMsg;
import org.thingsboard.server.common.msg.TbMsgMetaData;

import java.lang.reflect.Proxy;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Düğüm sınıfı testleri: TbContext ve dış çağrı yürütücüsü Proxy ile sahte, Bot API yerel HttpServer. */
class TelegramNodeTest {

    private static final String TOKEN = "123456:TEST-TOKEN-not-a-real-bot";
    private static final ObjectMapper MAPPER = new ObjectMapper();

    private HttpServer server;
    private final List<JsonNode> requests = new ArrayList<>();
    private volatile int status = 200;
    private volatile String reply = "{\"ok\":true,\"result\":{\"message_id\":77}}";

    private final List<TbMsg> success = new ArrayList<>();
    private final List<TbMsg> failure = new ArrayList<>();
    private final ListeningExecutor executor = (ListeningExecutor) Proxy.newProxyInstance(
            ListeningExecutor.class.getClassLoader(), new Class<?>[]{ListeningExecutor.class},
            (proxy, method, args) -> {
                if (method.getName().equals("executeAsync") && args[0] instanceof Callable<?> c) {
                    try {
                        return Futures.immediateFuture(c.call());
                    } catch (Exception e) {
                        return Futures.immediateFailedFuture(e);
                    }
                }
                throw new UnsupportedOperationException(method.getName());
            });
    private final TbContext ctx = (TbContext) Proxy.newProxyInstance(TbContext.class.getClassLoader(), new Class<?>[]{TbContext.class},
            (proxy, method, args) -> switch (method.getName()) {
                case "tellSuccess" -> { success.add((TbMsg) args[0]); yield null; }
                case "tellFailure" -> { failure.add((TbMsg) args[0]); yield null; }
                case "getExternalCallExecutor" -> executor;
                default -> throw new UnsupportedOperationException(method.getName());
            });

    @BeforeEach
    void start() throws Exception {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/", exchange -> {
            synchronized (requests) {
                requests.add(MAPPER.readTree(exchange.getRequestBody()));
            }
            byte[] body = reply.getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(status, body.length);
            exchange.getResponseBody().write(body);
            exchange.close();
        });
        server.start();
    }

    @AfterEach
    void stop() {
        server.stop(0);
    }

    private TelegramNode node(String chatId, int maxPerMinute) throws TbNodeException {
        ObjectNode cfg = MAPPER.valueToTree(new TelegramNodeConfiguration().defaultConfiguration());
        cfg.put("botToken", TOKEN).put("chatId", chatId).put("maxMessagesPerMinute", maxPerMinute).put("timeoutMs", 3000)
                .put("apiBaseUrl", "http://127.0.0.1:" + server.getAddress().getPort())
                .put("messageTemplate", "${deviceName}: $[temperature] °C");
        TelegramNode n = new TelegramNode();
        n.init(ctx, new TbNodeConfiguration(cfg));
        return n;
    }

    private static TbMsg msg(double temperature) {
        TbMsgMetaData md = new TbMsgMetaData();
        md.putValue("deviceName", "campus-a-101-env");
        return TbMsg.newMsg().type(TbMsgType.POST_TELEMETRY_REQUEST).originator(new DeviceId(UUID.randomUUID()))
                .metaData(md).data("{\"temperature\": " + temperature + "}").build();
    }

    @Test
    void templateIsFilledAndSuccessCarriesMessageId() throws Exception {
        node("ALERT", 10).onMsg(ctx, msg(41.5));
        assertEquals(1, success.size());
        assertEquals("sent", success.get(0).getMetaData().getValue("telegramStatus"));
        assertEquals("77", success.get(0).getMetaData().getValue("telegramMessageId"));
        assertEquals("ALERT", requests.get(0).get("chat_id").asText());
        assertEquals("campus-a-101-env: 41.5 °C", requests.get(0).get("text").asText());
    }

    @Test
    void apiErrorGoesToFailureWithoutToken() throws Exception {
        status = 429;
        reply = "{\"ok\":false,\"error_code\":429,\"description\":\"Too Many Requests\",\"parameters\":{\"retry_after\":7}}";
        node("ALERT", 10).onMsg(ctx, msg(41.5));
        assertEquals(1, failure.size());
        TbMsgMetaData md = failure.get(0).getMetaData();
        assertEquals("failed", md.getValue("telegramStatus"));
        assertEquals("7", md.getValue("telegramRetryAfter"));
        assertFalse(md.getValue("telegramError").contains(TOKEN));
    }

    @Test
    void perMinuteLimitFailsWithoutCallingApi() throws Exception {
        TelegramNode n = node("ALERT", 1);
        n.onMsg(ctx, msg(41.5));
        n.onMsg(ctx, msg(42.0));
        assertEquals(1, success.size());
        assertEquals(1, failure.size());
        assertTrue(failure.get(0).getMetaData().getValue("telegramError").contains("sınır"));
        assertEquals(1, requests.size());
    }

    @Test
    void blankChatIdOrBadParseModeFailsInit() {
        assertThrows(TbNodeException.class, () -> node(" ", 10));
        ObjectNode cfg = MAPPER.valueToTree(new TelegramNodeConfiguration().defaultConfiguration());
        cfg.put("botToken", TOKEN).put("chatId", "ALERT").put("parseMode", "Markdown");
        assertThrows(TbNodeException.class, () -> new TelegramNode().init(ctx, new TbNodeConfiguration(cfg)));
    }
}
