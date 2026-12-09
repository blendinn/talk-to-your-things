package com.ttyt.rule.analytics;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.junit.jupiter.api.Test;
import org.thingsboard.common.util.JacksonUtil;
import org.thingsboard.rule.engine.api.TbContext;
import org.thingsboard.rule.engine.api.TbNodeConfiguration;
import org.thingsboard.rule.engine.api.TbNodeException;
import org.thingsboard.server.common.data.id.DeviceId;
import org.thingsboard.server.common.data.msg.TbMsgType;
import org.thingsboard.server.common.msg.TbMsg;
import org.thingsboard.server.common.msg.TbMsgMetaData;

import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Düğüm sınıfı testleri: TbContext, Mockito olmadan java.lang.reflect.Proxy ile sahtelenir. */
class AnomalyDetectionNodeTest {

    private static final long STEP_MS = 600_000L;

    /** tellSuccess/tellFailure çağrılarını kaydeden sahte bağlam. */
    static final class FakeCtx {
        final List<TbMsg> success = new ArrayList<>();
        final List<TbMsg> failure = new ArrayList<>();
        final TbContext ctx = (TbContext) Proxy.newProxyInstance(TbContext.class.getClassLoader(), new Class<?>[]{TbContext.class},
                (proxy, method, args) -> {
                    switch (method.getName()) {
                        case "tellSuccess" -> success.add((TbMsg) args[0]);
                        case "tellFailure" -> failure.add((TbMsg) args[0]);
                        default -> throw new UnsupportedOperationException(method.getName());
                    }
                    return null;
                });
    }

    private static AnomalyDetectionNode node(FakeCtx f, String valueKey) throws TbNodeException {
        ObjectNode cfg = (ObjectNode) JacksonUtil.valueToTree(new AnomalyDetectionNodeConfiguration().defaultConfiguration());
        cfg.put("valueKey", valueKey).put("outputPrefix", "k1_temp_");
        AnomalyDetectionNode n = new AnomalyDetectionNode();
        n.init(f.ctx, new TbNodeConfiguration(cfg));
        return n;
    }

    private static TbMsg msg(UUID device, long ts, String json) {
        TbMsgMetaData md = new TbMsgMetaData();
        md.putValue("ts", String.valueOf(ts));
        return TbMsg.newMsg().type(TbMsgType.POST_TELEMETRY_REQUEST).originator(new DeviceId(device))
                .metaData(md).data(json).build();
    }

    /** Günlük dalga + küçük belirlenimci gürültü (21 ± 2 °C). */
    private static double temp(int i) {
        return 21.0 + 2.0 * Math.sin(2 * Math.PI * i * STEP_MS / 86_400_000.0) + 0.1 * Math.sin(i * 1.7);
    }

    @Test
    void blankValueKeyFailsInit() {
        assertThrows(TbNodeException.class, () -> node(new FakeCtx(), " "));
    }

    @Test
    void missingOrNonNumericValueGoesToFailure() throws Exception {
        FakeCtx f = new FakeCtx();
        AnomalyDetectionNode n = node(f, "temperature");
        n.onMsg(f.ctx, msg(UUID.randomUUID(), 0, "{\"humidity\": 40}"));
        n.onMsg(f.ctx, msg(UUID.randomUUID(), 0, "{\"temperature\": \"sıcak\"}"));
        assertEquals(2, f.failure.size());
        assertTrue(f.success.isEmpty());
    }

    @Test
    void successCarriesPrefixedOutputsOnly() throws Exception {
        FakeCtx f = new FakeCtx();
        AnomalyDetectionNode n = node(f, "temperature");
        n.onMsg(f.ctx, msg(UUID.randomUUID(), 0, "{\"temperature\": 21.5, \"humidity\": 40}"));
        JsonNode out = JacksonUtil.toJsonNode(f.success.get(0).getData());
        List<String> keys = new ArrayList<>();
        out.fieldNames().forEachRemaining(keys::add);
        assertEquals(List.of("k1_temp_zscore", "k1_temp_anomaly", "k1_temp_rule", "k1_temp_baseline", "k1_temp_sigma"), keys);
        assertEquals(0, out.get("k1_temp_anomaly").asInt(), "ısınma döneminde bayrak kalkmaz");
    }

    @Test
    void spikeAfterWarmupIsFlaggedAndStateIsPerDevice() throws Exception {
        FakeCtx f = new FakeCtx();
        AnomalyDetectionNode n = node(f, "temperature");
        UUID a = UUID.randomUUID();
        UUID b = UUID.randomUUID();
        int warm = 500;
        for (int i = 0; i < warm; i++) {
            n.onMsg(f.ctx, msg(a, i * STEP_MS, "{\"temperature\": " + temp(i) + "}"));
        }
        n.onMsg(f.ctx, msg(a, warm * STEP_MS, "{\"temperature\": " + (temp(warm) + 8.0) + "}"));
        JsonNode spike = JacksonUtil.toJsonNode(f.success.get(warm).getData());
        assertEquals(1, spike.get("k1_temp_anomaly").asInt(), "A cihazında ısınmadan sonra sıçrama bayraklanır");
        assertTrue(spike.get("k1_temp_zscore").asDouble() > 4.0);

        // B cihazının dedektörü ayrı: aynı sıçrama değeri B için ilk örnektir, ısınmadadır
        n.onMsg(f.ctx, msg(b, warm * STEP_MS, "{\"temperature\": " + (temp(warm) + 8.0) + "}"));
        assertEquals(0, JacksonUtil.toJsonNode(f.success.get(warm + 1).getData()).get("k1_temp_anomaly").asInt());
        assertTrue(f.failure.isEmpty());
    }
}
