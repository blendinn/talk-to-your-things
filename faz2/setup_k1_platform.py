"""Faz 2 -- Platformda "K1 anomaly chain" kural zincirini, onu kullanan cihaz profilini ve iki cihazı kurar.

  Kural zinciri: Message Type Switch -(Post telemetry)-> Save Timeseries (ham veri)
                                     -(Post telemetry)-> anomaly detection -(Success)-> Save Timeseries (k1_* çıktıları)
  Cihaz profili: capstone-anomaly-k1 (varsayılan kural zinciri = K1 anomaly chain)
  Cihazlar:      anomaly-sensor-k1-a (veri seti A), anomaly-sensor-k1-b (veri seti B)

Çıktılar: faz2/data/ids_k1.json; cihaz erişim anahtarları faz1/data/device_token_k1_a.local ve faz1/data_b/device_token_k1_b.local
Önkoşul: anomaly-node.jar kurulu ve ThingsBoard yeniden başlatılmış olmalı (deploy-k1.sh).
Kullanım (WSL):  bash ../faz1/wsl-run.sh setup_k1_platform.py
"""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, FAZ1)
from tb_client import TB, load_env  # noqa: E402

CHAIN_NAME = "K1 anomaly chain"
PROFILE_NAME = "capstone-anomaly-k1"
DEVICES = [("anomaly-sensor-k1-a", os.path.join(FAZ1, "data", "device_token_k1_a.local")),
           ("anomaly-sensor-k1-b", os.path.join(FAZ1, "data_b", "device_token_k1_b.local"))]
NODE_CLASS = "org.thingsboard.rule.engine.node.analytics.TbAnomalyDetectionNode"

NODE_CONFIG = {  # varsayılanlar (TbAnomalyDetectionNodeConfiguration ile aynı)
    "valueKey": "temperature", "outputPrefix": "k1_", "periodSeconds": 86400.0, "harmonics": 1,
    "forgettingFactor": 0.999, "warmupSamples": 360, "residualAlpha": 0.02, "pointThreshold": 4.0,
    "runThreshold": 3.0, "runLength": 3, "cusumSlack": 0.5, "cusumThreshold": 8.0, "cusumCap": 12.0,
    "calmThreshold": 1.0, "calmLength": 3, "flatWindow": 10, "flatStd": 0.01, "minSigma": 0.05,
    "maxFlagRun": 360, "rlsInit": 1000.0,
}


def node(type_, name, config, x, y, version=None):
    n = {"additionalInfo": {"layoutX": x, "layoutY": y}, "type": type_, "name": name,
         "debugFailures": False, "debugAll": False, "configuration": config}
    if version is not None:
        n["configurationVersion"] = version
    return n


def main():
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)

    # 0) düğüm platformda kayıtlı mı?
    comps = tb.req("GET", "/api/components?componentTypes=TRANSFORMATION")
    names = [c["clazz"] for c in comps]
    if NODE_CLASS not in names:
        raise SystemExit("anomaly detection düğümü platformda kayıtlı değil (deploy-k1.sh çalıştırıldı mı?)")
    print("düğüm kayıtlı:", NODE_CLASS)

    # 1) kural zinciri (varsa yeniden kullan)
    chains = tb.req("GET", "/api/ruleChains?pageSize=100&page=0&type=CORE")["data"]
    chain = next((c for c in chains if c["name"] == CHAIN_NAME), None)
    if chain is None:
        chain = tb.req("POST", "/api/ruleChain", {
            "name": CHAIN_NAME, "type": "CORE", "debugMode": False, "root": False,
            "additionalInfo": {"description": "Capstone Kademe 1: anomaly detection düğümü"}})
        print("kural zinciri oluşturuldu:", chain["id"]["id"])
    else:
        print("kural zinciri var:", chain["id"]["id"])
    chain_id = chain["id"]["id"]

    nodes = [
        node("org.thingsboard.rule.engine.filter.TbMsgTypeSwitchNode", "Message Type Switch", {"version": 0}, 330, 220),
        node("org.thingsboard.rule.engine.telemetry.TbMsgTimeseriesNode", "Save raw telemetry",
             {"defaultTTL": 0, "useServerTs": False, "processingSettings": {"type": "ON_EVERY_MESSAGE"}}, 640, 120, 1),
        node(NODE_CLASS, "anomaly detection", NODE_CONFIG, 640, 330, 0),
        node("org.thingsboard.rule.engine.telemetry.TbMsgTimeseriesNode", "Save K1 outputs",
             {"defaultTTL": 0, "useServerTs": False, "processingSettings": {"type": "ON_EVERY_MESSAGE"}}, 960, 330, 1),
    ]
    connections = [{"fromIndex": 0, "toIndex": 1, "type": "Post telemetry"},
                   {"fromIndex": 0, "toIndex": 2, "type": "Post telemetry"},
                   {"fromIndex": 2, "toIndex": 3, "type": "Success"}]
    tb.req("POST", "/api/ruleChain/metadata", {
        "ruleChainId": {"entityType": "RULE_CHAIN", "id": chain_id},
        "firstNodeIndex": 0, "nodes": nodes, "connections": connections, "ruleChainConnections": []})
    print("kural zinciri metadata yazıldı (4 düğüm, 3 bağlantı)")

    # 2) cihaz profili: varsayılanın kopyası + varsayılan kural zinciri
    profile = tb.find_device_profile(PROFILE_NAME)
    rc_ref = {"entityType": "RULE_CHAIN", "id": chain_id}
    if profile is None:
        default = tb.find_device_profile("default")
        body = copy.deepcopy(tb.req("GET", f"/api/deviceProfile/{default['id']['id']}"))
        for key in ("id", "createdTime", "tenantId"):
            body.pop(key, None)
        body.update({"name": PROFILE_NAME, "default": False, "defaultRuleChainId": rc_ref,
                     "description": "Capstone: Kademe 1 (anomaly detection düğümü) profili"})
        profile = tb.req("POST", "/api/deviceProfile", body)
        print("cihaz profili oluşturuldu:", profile["id"]["id"])
    else:
        full = tb.req("GET", f"/api/deviceProfile/{profile['id']['id']}")
        if full.get("defaultRuleChainId") != rc_ref:
            full["defaultRuleChainId"] = rc_ref
            profile = tb.req("POST", "/api/deviceProfile", full)
        print("cihaz profili var:", profile["id"]["id"])
    profile_id = profile["id"]["id"]

    # 3) cihazlar
    ids = {"chain_id": chain_id, "profile_id": profile_id, "devices": {}}
    for name, token_file in DEVICES:
        dev = tb.find_device(name)
        if dev is None:
            dev = tb.req("POST", "/api/device", {
                "name": name, "label": "Capstone K1 cihazı",
                "deviceProfileId": {"entityType": "DEVICE_PROFILE", "id": profile_id}})
            print("cihaz oluşturuldu:", name, dev["id"]["id"])
        else:
            print("cihaz var:", name, dev["id"]["id"])
        os.makedirs(os.path.dirname(token_file), exist_ok=True)
        with open(token_file, "w", encoding="utf-8") as fh:
            fh.write(tb.device_token(dev["id"]["id"]))
        ids["devices"][name] = {"id": dev["id"]["id"], "token_file": os.path.relpath(token_file, FAZ1)}
    with open(os.path.join(HERE, "data", "ids_k1.json"), "w", encoding="utf-8") as fh:
        json.dump(ids, fh, indent=2)
    print("faz2/data/ids_k1.json yazıldı")


if __name__ == "__main__":
    main()
