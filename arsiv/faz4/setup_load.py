"""Faz 4 -- Yük testi için dört "yol" ve her birine N cihaz kurar (tekrar çalıştırılabilir).

Yollar (aynı cihaz sayısı, aynı veri, aynı MQTT girişi; tek fark verinin platformda izlediği yol):
  min   Asgari kural zinciri: Message Type Switch -> Save Timeseries           (tabana en yakın: yalnızca kaydet)
  root  Varsayılan profil + kök kural zinciri, calculated field yok            (kutudan çıktığı gibi taban platform)
  k1    K1 kural zinciri: kaydet + anomaly detection düğümü + ikinci kaydet    (Faz 2 düğümü)
  cf    capstone-anomaly profili: kök zincir + K0 calculated field'ları        (Faz 1, koda dokunmadan)

Çıktılar: data/ids_load.json (cihaz kimlikleri), data/tokens_load.local.json (erişim anahtarları; yerel, paylaşılmaz)
Önkoşul: Faz 1 (capstone-anomaly profili + CF'ler) ve Faz 2 (capstone-anomaly-k1 profili) kurulmuş olmalı.
Kullanım (WSL):  bash ../faz1/wsl-run.sh setup_load.py [--devices 50]
"""
import argparse
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, FAZ1)
from ttyt_client import TB, load_env  # noqa: E402

MIN_CHAIN = "Load min chain"
MIN_PROFILE = "capstone-load-min"

PATHS = {
    "min": {"profile": MIN_PROFILE, "keys": ["temperature"]},
    "root": {"profile": "default", "keys": ["temperature"]},
    "k1": {"profile": "capstone-anomaly-k1", "keys": ["temperature", "k1_zscore"]},
    "cf": {"profile": "capstone-anomaly", "keys": ["temperature", "zscore"]},
}


def node(type_, name, config, x, y, version=None):
    n = {"additionalInfo": {"layoutX": x, "layoutY": y}, "type": type_, "name": name,
         "debugFailures": False, "debugAll": False, "configuration": config}
    if version is not None:
        n["configurationVersion"] = version
    return n


def ensure_min_profile(tb):
    chains = tb.req("GET", "/api/ruleChains?pageSize=100&page=0&type=CORE")["data"]
    chain = next((c for c in chains if c["name"] == MIN_CHAIN), None)
    if chain is None:
        chain = tb.req("POST", "/api/ruleChain", {
            "name": MIN_CHAIN, "type": "CORE", "debugMode": False, "root": False,
            "additionalInfo": {"description": "Capstone Faz 4: yük testi için asgari zincir (yalnızca kaydet)"}})
        print("kural zinciri oluşturuldu:", MIN_CHAIN)
    chain_id = chain["id"]["id"]
    nodes = [
        node("org.thingsboard.rule.engine.filter.TbMsgTypeSwitchNode", "Message Type Switch", {"version": 0}, 330, 220),
        node("org.thingsboard.rule.engine.telemetry.TbMsgTimeseriesNode", "Save raw telemetry",
             {"defaultTTL": 0, "useServerTs": False, "processingSettings": {"type": "ON_EVERY_MESSAGE"}}, 640, 120, 1),
    ]
    tb.req("POST", "/api/ruleChain/metadata", {
        "ruleChainId": {"entityType": "RULE_CHAIN", "id": chain_id},
        "firstNodeIndex": 0, "nodes": nodes,
        "connections": [{"fromIndex": 0, "toIndex": 1, "type": "Post telemetry"}], "ruleChainConnections": []})
    rc_ref = {"entityType": "RULE_CHAIN", "id": chain_id}
    profile = tb.find_device_profile(MIN_PROFILE)
    if profile is None:
        default = tb.find_device_profile("default")
        body = copy.deepcopy(tb.req("GET", f"/api/deviceProfile/{default['id']['id']}"))
        for key in ("id", "createdTime", "tenantId"):
            body.pop(key, None)
        body.update({"name": MIN_PROFILE, "default": False, "defaultRuleChainId": rc_ref,
                     "description": "Capstone Faz 4: asgari zincirli yük testi profili"})
        profile = tb.req("POST", "/api/deviceProfile", body)
        print("cihaz profili oluşturuldu:", MIN_PROFILE)
    else:
        full = tb.req("GET", f"/api/deviceProfile/{profile['id']['id']}")
        if full.get("defaultRuleChainId") != rc_ref:
            full["defaultRuleChainId"] = rc_ref
            profile = tb.req("POST", "/api/deviceProfile", full)
    return profile


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--devices", type=int, default=50)
    args = ap.parse_args()
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)

    ensure_min_profile(tb)
    ids, tokens = {}, {}
    for path, spec in PATHS.items():
        profile = tb.find_device_profile(spec["profile"])
        if profile is None:
            raise SystemExit(f"cihaz profili yok: {spec['profile']} (önceki fazların kurulumunu çalıştırın)")
        pid = profile["id"]["id"]
        full = tb.req("GET", f"/api/deviceProfile/{pid}")
        chain = full.get("defaultRuleChainId")
        cfs = tb.req("GET", f"/api/calculatedField/DEVICE_PROFILE/{pid}?pageSize=100&page=0")["data"]
        print(f"[{path}] profil={spec['profile']} zincir={'özel' if chain else 'kök'} CF={[c['name'] for c in cfs]}")
        devices = []
        for i in range(1, args.devices + 1):
            name = f"load-{path}-{i:02d}"
            dev = tb.find_device(name)
            if dev is None:
                dev = tb.req("POST", "/api/device", {
                    "name": name, "label": "Capstone Faz 4 yük testi cihazı",
                    "deviceProfileId": {"entityType": "DEVICE_PROFILE", "id": pid}})
            elif dev["deviceProfileId"]["id"] != pid:
                raise SystemExit(f"{name} başka profilde, elle düzeltin")
            devices.append({"name": name, "id": dev["id"]["id"]})
            tokens[name] = tb.device_token(dev["id"]["id"])
        ids[path] = {"profile": spec["profile"], "profile_id": pid, "keys": spec["keys"], "devices": devices}
        print(f"[{path}] {len(devices)} cihaz hazır")
    with open(os.path.join(HERE, "data", "ids_load.json"), "w", encoding="utf-8") as fh:
        json.dump(ids, fh, indent=2)
    with open(os.path.join(HERE, "data", "tokens_load.local.json"), "w", encoding="utf-8") as fh:
        json.dump(tokens, fh, indent=2)
    print("data/ids_load.json ve data/tokens_load.local.json yazıldı")


if __name__ == "__main__":
    main()
