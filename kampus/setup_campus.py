"""Faz 3 -- Akıllı Kampüs'ü platformda REST API ile kurar (tekrar çalıştırılabilir).

Kurulanlar:
  * Varlık profilleri (Campus, Building), varlıklar (Kampüs, A Blok, B Blok, Yurt) ve "Contains" ilişkileri
  * Kural zinciri "Campus K1 chain": ham veri kaydı + üç anomaly detection düğümü (temperature, power_kw, flow_lpm)
    + G3 dalı: "Alarm Created" -> K1 alarmı mı? -> REST "ai explain" (ttyt-api /internal/explain; açıklama alarma yorum
    olarak yazılır) -> --telegram-chat verilirse AI açıklamalı ya da (AI yoksa) açıklamasız Telegram uyarısı
  * Cihaz profilleri (campus-env-sensor, campus-energy-meter, campus-water-meter; varsayılan kural zinciri = Campus K1 chain)
  * 12 cihaz (+ bina ilişkileri), erişim anahtarları arsiv/faz3/data/device_tokens.local.json içine
  * Calculated field'lar: K1 anomalisi ve yüksek CO2 için ALARM CF'leri; bina ve kampüs toplamları için aggregation CF'leri

Önkoşul: güncel anomaly-node.jar kurulu ve TTYT yeniden başlatılmış (anomali-dugumu/deploy-k1.sh).
Kullanım (WSL):  bash ../kampus/wsl-run.sh setup_campus.py
                 bash ../kampus/wsl-run.sh setup_campus.py --chain-only [--telegram-chat CHAT_ID]   # yalnızca zinciri güncelle
"""
import argparse
import copy
import json
import os
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, HERE)
from ttyt_client import TB, load_env  # noqa: E402
import campus_common as cc  # noqa: E402

CHAIN_NAME = "Campus K1 chain"
NODE_CLASS = "com.ttyt.rule.analytics.AnomalyDetectionNode"
EXPLAIN_URL = "http://127.0.0.1:8000/internal/explain"
REST_CLASS = "org.thingsboard.rule.engine.rest.TbRestApiCallNode"
FILTER_CLASS = "org.thingsboard.rule.engine.filter.TbJsFilterNode"
TELEGRAM_CLASS = "com.ttyt.rule.notification.TelegramNode"
ALERT = "⚠️ $[originatorName]: $[type] ($[severity])"
DEBUG = {"failuresEnabled": True, "allEnabled": False, "allEnabledUntil": 0}


def node(type_, name, config, x, y, version=None):
    n = {"additionalInfo": {"layoutX": x, "layoutY": y}, "type": type_, "name": name,
         "debugFailures": False, "debugAll": False, "configuration": config}
    if version is not None:
        n["configurationVersion"] = version
    return n


def numeric_filter(argument, operation, value):
    return {"argument": argument, "valueType": "NUMERIC", "operation": "AND",
            "predicates": [{"type": "NUMERIC", "operation": operation,
                            "value": {"staticValue": value, "dynamicValueArgument": None}}]}


def alarm_condition(argument, operation, value):
    return {"condition": {"type": "SIMPLE",
                          "expression": {"type": "SIMPLE", "filters": [numeric_filter(argument, operation, value)], "operation": "AND"},
                          "schedule": None},
            "alarmDetails": None, "dashboardId": None}


def alarm_cf(entity, name, key, create_sev, create_op, create_val, clear_op, clear_val):
    return {"type": "ALARM", "name": name, "entityId": entity, "debugSettings": DEBUG, "configurationVersion": 0,
            "configuration": {"type": "ALARM",
                              "arguments": {"v": {"refEntityKey": {"key": key, "type": "TS_LATEST"}}},
                              "createRules": {create_sev: alarm_condition("v", create_op, create_val)},
                              "clearRule": alarm_condition("v", clear_op, clear_val),
                              "propagate": True, "propagateToOwner": False, "propagateToTenant": False,
                              "propagateRelationTypes": None, "output": None}}


def aggregation_cf(entity, name, in_key, out_key):
    return {"type": "RELATED_ENTITIES_AGGREGATION", "name": name, "entityId": entity, "debugSettings": DEBUG,
            "configurationVersion": 0,
            "configuration": {"type": "RELATED_ENTITIES_AGGREGATION",
                              "relation": {"direction": "FROM", "relationType": "Contains"},
                              # defaultValue yok: varsayılan, CF açılışında "şimdi" zamanlı sahte 0 toplam yazıyordu (pano 0 kW)
                              "arguments": {in_key: {"refEntityKey": {"key": in_key, "type": "TS_LATEST"}}},
                              "deduplicationIntervalInSec": 10,
                              "metrics": {out_key: {"function": "SUM", "input": {"type": "key", "key": in_key}}},
                              "output": {"type": "TIME_SERIES",
                                         "strategy": {"type": "IMMEDIATE", "ttl": 0, "saveTimeSeries": True, "saveLatest": True,
                                                      "sendWsUpdate": True, "processCfs": True},
                                         "decimalsByDefault": 2},
                              # 4.3 şemasında RelatedEntitiesAggregation için scheduledUpdateEnabled alanı yoktur
                              # (zamanlanmış güncelleme her zaman açıktır ve en az 10 sn aralık ister).
                              "useLatestTs": True, "scheduledUpdateInterval": 10}}


def clone_profile(tb, kind, name, extra):
    """Varsayılan cihaz/varlık profilinin kopyası. kind: 'device' | 'asset'."""
    if kind == "device":
        existing = tb.find_device_profile(name)
        default = tb.find_device_profile("default")
        get_path, post_path = "/api/deviceProfile/", "/api/deviceProfile"
    else:
        items = tb.req("GET", "/api/assetProfiles?pageSize=100&page=0")["data"]
        existing = next((p for p in items if p["name"] == name), None)
        default = next(p for p in items if p["name"] == "default")
        get_path, post_path = "/api/assetProfile/", "/api/assetProfile"
    if existing is not None:
        full = tb.req("GET", get_path + existing["id"]["id"])
        if any(full.get(k) != v for k, v in extra.items()):
            full.update(extra)
            full = tb.req("POST", post_path, full)
        return full["id"]["id"]
    body = copy.deepcopy(tb.req("GET", get_path + default["id"]["id"]))
    for key in ("id", "createdTime", "tenantId"):
        body.pop(key, None)
    body.update({"name": name, "default": False})
    body.update(extra)
    return tb.req("POST", post_path, body)["id"]["id"]


def find_asset(tb, name):
    try:
        return tb.req("GET", "/api/tenant/assets?assetName=" + urllib.parse.quote(name))
    except RuntimeError:
        return None


def relate(tb, from_type, from_id, to_type, to_id):
    tb.req("POST", "/api/relation", {"from": {"entityType": from_type, "id": from_id}, "to": {"entityType": to_type, "id": to_id},
                                     "type": "Contains", "typeGroup": "COMMON"})


def default_config(tb, clazz):
    for ctype in ("FILTER", "EXTERNAL"):
        for c in tb.req("GET", f"/api/components/{ctype}?ruleChainType=CORE"):
            if c["clazz"] == clazz:
                return c["configurationDescriptor"]["nodeDefinition"]["defaultConfiguration"], c.get("configurationVersion", 0)
    raise SystemExit(f"bileşen bulunamadı: {clazz}")


def apply_chain(tb, telegram_chat=None, api_base="https://api.telegram.org", token=""):
    """Kural zincirini kurar ya da günceller; zincir kimliğini döner."""
    chains = tb.req("GET", "/api/ruleChains?pageSize=100&page=0&type=CORE")["data"]
    chain = next((c for c in chains if c["name"] == CHAIN_NAME), None)
    if chain is None:
        chain = tb.req("POST", "/api/ruleChain", {"name": CHAIN_NAME, "type": "CORE", "debugMode": False, "root": False,
                                                  "additionalInfo": {"description": "Capstone Faz 3: kampüs için üç K1 düğümü"}})
    chain_id = chain["id"]["id"]
    save_cfg = {"defaultTTL": 0, "useServerTs": False, "processingSettings": {"type": "ON_EVERY_MESSAGE"}}
    nodes = [node("org.thingsboard.rule.engine.filter.TbMsgTypeSwitchNode", "Message Type Switch", {"version": 0}, 300, 260),
             node("org.thingsboard.rule.engine.telemetry.TbMsgTimeseriesNode", "Save raw telemetry", save_cfg, 620, 60, 1)]
    connections = [{"fromIndex": 0, "toIndex": 1, "type": "Post telemetry"}]
    save_k1_index = 5
    y = 200
    for key in cc.MONITORED:
        idx = len(nodes)
        nodes.append(node(NODE_CLASS, f"K1 {key}", cc.node_config(key), 620, y, 0))
        connections.append({"fromIndex": 0, "toIndex": idx, "type": "Post telemetry"})
        connections.append({"fromIndex": idx, "toIndex": save_k1_index, "type": "Success"})
        y += 130
    assert len(nodes) == save_k1_index
    nodes.append(node("org.thingsboard.rule.engine.telemetry.TbMsgTimeseriesNode", "Save K1 outputs", save_cfg, 960, 330, 1))

    # G3: K1 alarmı oluşunca (ALARM CF -> "Alarm Created", veri = alarm JSON) yerel AI açıklaması
    flt, flt_ver = default_config(tb, FILTER_CLASS)
    flt = {**flt, "scriptLang": "TBEL", "tbelScript": "return msg.type != null && msg.type.contains('(K1)');"}
    rest, rest_ver = default_config(tb, REST_CLASS)
    rest = copy.deepcopy(rest)
    rest.update({"restEndpointUrlPattern": EXPLAIN_URL, "requestMethod": "POST", "readTimeoutMs": 90000,
                 "headers": {"Content-Type": "application/json"}})
    k1_filter = len(nodes)
    nodes.append(node(FILTER_CLASS, "K1 alarm?", flt, 620, 620, flt_ver))
    nodes.append(node(REST_CLASS, "ai explain", rest, 960, 620, rest_ver))
    connections += [{"fromIndex": 0, "toIndex": k1_filter, "type": "Alarm Created"},
                    {"fromIndex": k1_filter, "toIndex": k1_filter + 1, "type": "True"}]
    if telegram_chat:
        tg, tg_ver = default_config(tb, TELEGRAM_CLASS)
        base = {**tg, "botToken": token, "chatId": telegram_chat, "apiBaseUrl": api_base,
                "timeoutMs": 5000, "maxMessagesPerMinute": 10}  # boş anahtar: TTYT_TELEGRAM_BOT_TOKEN (TTYT ortamı)
        nodes.append(node(TELEGRAM_CLASS, "alarm explained", {**base, "messageTemplate": ALERT + "\nAI açıklaması: $[aciklama]"}, 1300, 570, tg_ver))
        nodes.append(node(TELEGRAM_CLASS, "alarm plain", {**base, "messageTemplate": ALERT}, 1300, 690, tg_ver))
        connections += [{"fromIndex": k1_filter + 1, "toIndex": k1_filter + 2, "type": "Success"},
                        {"fromIndex": k1_filter + 1, "toIndex": k1_filter + 3, "type": "Failure"}]
    tb.req("POST", "/api/ruleChain/metadata", {"ruleChainId": {"entityType": "RULE_CHAIN", "id": chain_id},
                                              "firstNodeIndex": 0, "nodes": nodes, "connections": connections, "ruleChainConnections": []})
    print("kural zinciri hazır:", chain_id, f"({len(nodes)} düğüm)")
    return chain_id


def main():
    ap = argparse.ArgumentParser(description="Akıllı Kampüs kurulumu")
    ap.add_argument("--buildings", type=int, default=3)
    ap.add_argument("--devices-per-building", type=int, default=4)
    ap.add_argument("--chain-only", action="store_true", help="yalnızca kural zincirini güncelle")
    ap.add_argument("--telegram-chat", metavar="CHAT_ID", help="K1 alarmlarını bu Telegram sohbetine gönder")
    args = ap.parse_args()
    cc.configure(args.buildings, args.devices_per_building)
    env = load_env(os.path.join(HERE, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    ids = {}

    if NODE_CLASS not in [c["clazz"] for c in tb.req("GET", "/api/components?componentTypes=TRANSFORMATION")]:
        raise SystemExit("anomaly detection düğümü kayıtlı değil (deploy-k1.sh)")

    # 1) kural zinciri
    chain_id = apply_chain(tb, args.telegram_chat)
    ids["chain_id"] = chain_id
    if args.chain_only:
        return

    # 2) profiller
    rc_ref = {"entityType": "RULE_CHAIN", "id": chain_id}
    dev_profiles = {}
    for pname in cc.DEVICE_PROFILES:
        dev_profiles[pname] = clone_profile(tb, "device", pname, {"defaultRuleChainId": rc_ref,
                                                                 "description": "Capstone Faz 3: akıllı kampüs"})
    asset_profiles = {n: clone_profile(tb, "asset", n, {"description": "Capstone Faz 3: akıllı kampüs"}) for n in ("Campus", "Building")}
    ids["device_profiles"], ids["asset_profiles"] = dev_profiles, asset_profiles
    print("profiller hazır:", list(dev_profiles), list(asset_profiles))

    # 3) varlıklar ve ilişkiler
    def ensure_asset(name, profile):
        a = find_asset(tb, name)
        if a is None:
            a = tb.req("POST", "/api/asset", {"name": name, "type": profile, "label": name,
                                              "assetProfileId": {"entityType": "ASSET_PROFILE", "id": asset_profiles[profile]}})
        return a["id"]["id"]
    campus_id = ensure_asset("Kampüs", "Campus")
    building_ids = {b["name"]: ensure_asset(b["name"], "Building") for b in cc.BUILDINGS}
    for bid in building_ids.values():
        relate(tb, "ASSET", campus_id, "ASSET", bid)
    ids["campus_id"], ids["building_ids"] = campus_id, building_ids

    # 4) cihazlar, anahtarlar, bina ilişkileri
    tokens, dev_ids = {}, {}
    for d in cc.devices():
        dev = tb.find_device(d["name"])
        if dev is None:
            dev = tb.req("POST", "/api/device", {"name": d["name"], "label": f"{d['building']} / {d['kind']}",
                                                 "deviceProfileId": {"entityType": "DEVICE_PROFILE", "id": dev_profiles[d["profile"]]}})
        dev_ids[d["name"]] = dev["id"]["id"]
        tokens[d["name"]] = tb.device_token(dev["id"]["id"])
        relate(tb, "ASSET", building_ids[d["building"]], "DEVICE", dev["id"]["id"])
    ids["devices"] = dev_ids
    with open(os.path.join(HERE, "data", "device_tokens.local.json"), "w", encoding="utf-8") as fh:
        json.dump(tokens, fh, indent=2)
    print(f"{len(dev_ids)} cihaz hazır, bina ilişkileri kuruldu")

    # 5) calculated field'lar (aynı adlıları silip yeniden oluştur; 4.3'te ALARM türü ayrı sorgulanır)
    def replace_cfs(entity_type, entity_id, cfs):
        names = {c["name"] for c in cfs}
        seen = set()
        for suffix in ("", "&type=ALARM"):
            existing = tb.req("GET", f"/api/calculatedField/{entity_type}/{entity_id}?pageSize=100&page=0{suffix}")["data"]
            for old in existing:
                old_id = old["id"]["id"]
                if old["name"] in names and old_id not in seen:
                    seen.add(old_id)
                    tb.req("DELETE", f"/api/calculatedField/{old_id}")
        out = []
        for cf in cfs:
            try:
                out.append(tb.req("POST", "/api/calculatedField", cf)["id"]["id"])
            except RuntimeError as err:
                print(f"  !! CF oluşturulamadı ({cf['name']}): {str(err)[:300]}")
        return out

    cf_ids = {}
    env = {"entityType": "DEVICE_PROFILE", "id": dev_profiles["campus-env-sensor"]}
    eng = {"entityType": "DEVICE_PROFILE", "id": dev_profiles["campus-energy-meter"]}
    wat = {"entityType": "DEVICE_PROFILE", "id": dev_profiles["campus-water-meter"]}
    cf_ids["env"] = replace_cfs("DEVICE_PROFILE", env["id"], [
        alarm_cf(env, "Temperature anomaly (K1)", "k1_temp_anomaly", "MAJOR", "GREATER", 0.5, "LESS_OR_EQUAL", 0.5),
        alarm_cf(env, "High CO2", "co2", "WARNING", "GREATER", 1000, "LESS_OR_EQUAL", 900)])
    cf_ids["energy"] = replace_cfs("DEVICE_PROFILE", eng["id"], [
        alarm_cf(eng, "Power anomaly (K1)", "k1_pwr_anomaly", "MAJOR", "GREATER", 0.5, "LESS_OR_EQUAL", 0.5)])
    cf_ids["water"] = replace_cfs("DEVICE_PROFILE", wat["id"], [
        alarm_cf(wat, "Water flow anomaly (K1)", "k1_flow_anomaly", "MAJOR", "GREATER", 0.5, "LESS_OR_EQUAL", 0.5)])
    bld = {"entityType": "ASSET_PROFILE", "id": asset_profiles["Building"]}
    cf_ids["building"] = replace_cfs("ASSET_PROFILE", bld["id"], [
        aggregation_cf(bld, "Building power (sum of meters)", "power_kw", "building_power_kw"),
        aggregation_cf(bld, "Building water flow (sum of meters)", "flow_lpm", "building_flow_lpm")])
    cmp_ = {"entityType": "ASSET_PROFILE", "id": asset_profiles["Campus"]}
    cf_ids["campus"] = replace_cfs("ASSET_PROFILE", cmp_["id"], [
        aggregation_cf(cmp_, "Campus power (sum of buildings)", "building_power_kw", "campus_power_kw")])
    ids["cf_ids"] = cf_ids
    print("calculated field'lar:", {k: len(v) for k, v in cf_ids.items()})

    with open(os.path.join(HERE, "data", "ids_campus.json"), "w", encoding="utf-8") as fh:
        json.dump(ids, fh, indent=2)
    print("arsiv/faz3/data/ids_campus.json yazıldı")


if __name__ == "__main__":
    main()
