package org.thingsboard.rule.engine.node.analytics;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.thingsboard.common.util.JacksonUtil;
import org.thingsboard.rule.engine.api.RuleNode;
import org.thingsboard.rule.engine.api.TbContext;
import org.thingsboard.rule.engine.api.TbNode;
import org.thingsboard.rule.engine.api.TbNodeConfiguration;
import org.thingsboard.rule.engine.api.TbNodeException;
import org.thingsboard.rule.engine.api.util.TbNodeUtils;
import org.thingsboard.server.common.data.plugin.ComponentType;
import org.thingsboard.server.common.msg.TbMsg;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Capstone Kademe 1: mevsimsellik farkındalıklı anomali tespiti.
 *
 * Her cihaz (mesajın kaynağı) için ayrı bir {@link AnomalyDetector} tutar. Gelen telemetri mesajındaki sayısal
 * anahtarı işler ve sonucu aynı kaynaktan yeni bir telemetri mesajı olarak "Success" ilişkisine gönderir.
 * Çıktı zamanı gelen mesajın zamanıdır (metadata "ts"), bu yüzden "Save Timeseries" düğümü doğru zamana yazar.
 *
 * Sınırlamalar: cihaz durumu bellektedir (servis yeniden başlayınca ısınma süreci yeniden başlar); düğüm,
 * mesajların zaman sırasına göre geldiğini varsayar.
 */
@RuleNode(
        type = ComponentType.TRANSFORMATION,
        name = "anomaly detection",
        configClazz = TbAnomalyDetectionNodeConfiguration.class,
        nodeDescription = "Telemetri anahtarında mevsimsellik farkındalıklı anomali tespiti (RLS taban çizgisi + nokta/seri/CUSUM/donma kuralları).",
        nodeDetails = "Her cihaz için günlük mevsimselliği çevrimiçi öğrenir ve artığı (ölçüm - taban çizgisi) izler. "
                + "Çıktı mesajı <code>{prefix}zscore</code>, <code>{prefix}anomaly</code> (0/1), <code>{prefix}rule</code> "
                + "(bit maskesi: 1 nokta, 2 seri, 4 cusum, 8 donma), <code>{prefix}baseline</code> ve <code>{prefix}sigma</code> "
                + "anahtarlarını içerir. Çıkışlar: <b>Success</b>, <b>Failure</b> (anahtar yok ya da sayısal değil)."
)
public class TbAnomalyDetectionNode implements TbNode {

    private TbAnomalyDetectionNodeConfiguration config;
    private AnomalyDetector.Params params;
    private final Map<UUID, AnomalyDetector> detectors = new ConcurrentHashMap<>();

    @Override
    public void init(TbContext ctx, TbNodeConfiguration configuration) throws TbNodeException {
        config = TbNodeUtils.convert(configuration, TbAnomalyDetectionNodeConfiguration.class);
        if (config.getValueKey() == null || config.getValueKey().isBlank()) {
            throw new TbNodeException("valueKey boş olamaz", true);
        }
        try {
            params = config.toParams();
        } catch (IllegalArgumentException e) {
            throw new TbNodeException("Geçersiz yapılandırma: " + e.getMessage(), true);
        }
        detectors.clear();
    }

    @Override
    public void onMsg(TbContext ctx, TbMsg msg) {
        JsonNode data = JacksonUtil.toJsonNode(msg.getData());
        JsonNode value = data == null ? null : data.get(config.getValueKey());
        if (value == null || !value.isNumber()) {
            ctx.tellFailure(msg, new TbNodeException("Mesajda sayısal '" + config.getValueKey() + "' anahtarı yok"));
            return;
        }
        UUID originator = msg.getOriginator().getId();
        AnomalyDetector detector = detectors.computeIfAbsent(originator, id -> new AnomalyDetector(params));
        AnomalyDetector.Result r = detector.process(msg.getMetaDataTs(), value.asDouble());

        String prefix = config.getOutputPrefix() == null ? "" : config.getOutputPrefix();
        ObjectNode out = JacksonUtil.newObjectNode();
        out.put(prefix + "zscore", r.z());
        out.put(prefix + "anomaly", r.flag() ? 1 : 0);
        out.put(prefix + "rule", r.rule());
        out.put(prefix + "baseline", r.baseline());
        out.put(prefix + "sigma", r.sigma());
        ctx.tellSuccess(msg.transform().data(JacksonUtil.toString(out)).build());
    }

    @Override
    public void destroy() {
        detectors.clear();
    }
}
