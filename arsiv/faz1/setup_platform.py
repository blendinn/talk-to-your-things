"""Faz 1 -- Platformda cihaz profili, cihaz ve Kademe 0 calculated field'larını kurar (tekrar çalıştırılabilir).

Oluşturulanlar:
  * Cihaz profili  "capstone-anomaly"      (varsayılan profilin kopyası)
  * Cihaz          "anomaly-sensor-01"
  * CF 1 (SCRIPT)  "K0 anomaly score"      : kayan pencere z-skoru + donma kuralı (TBEL, koda dokunmadan)
  * CF 2 (ALARM)   "Temperature anomaly K0": anomaly=1 olunca alarm üretir, 0 olunca temizler

Çıktılar: data/ids.json ve data/device_token.local (cihaz erişim anahtarı, yalnızca yerel örnek)

Kullanım (WSL):  bash wsl-run.sh setup_platform.py
"""
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ttyt_client import TB, load_env  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

PROFILE_NAME = "capstone-anomaly"
DEVICE_NAME = "anomaly-sensor-01"
CF_SCORE = "K0 anomaly score"
CF_ALARM = "Temperature anomaly K0"

WINDOW = 61          # son 61 örnek (1 dk aralıkla ~1 saat)
SHORT = 10           # donma kuralı için son 10 örnek
Z_THRESHOLD = 3.0
MIN_COUNT = 30       # pencerede en az bu kadar örnek olmadan z hesaplanmaz
STD_FLOOR = 0.05     # pencere std'si bunun altındaysa z=0 (sıfıra bölmeyi engeller)
FLAT_STD = 0.01      # son SHORT örneğin std'si bunun altındaysa "donma"

EXPRESSION = f"""// Kademe 0: kayan pencere z-skoru + donma (flatline) kuralı.
// Kod yazmadan, yalnızca calculated field + TBEL ile. Çıktı zamanı = son girdinin zamanı.
var thr = {Z_THRESHOLD};
var n = win.count();
var z = 0.0;
var wstd = 0.0;
var flat = 0;
if (n >= {MIN_COUNT}) {{
    wstd = win.std();
    if (wstd > {STD_FLOOR}) {{
        z = (win.last() - win.mean()) / wstd;
    }}
}}
if (last10.count() >= {SHORT} && last10.std() < {FLAT_STD}) {{
    flat = 1;
}}
var az = z < 0 ? -z : z;
var anomaly = (az >= thr || flat == 1) ? 1 : 0;
return {{
    ts: ctx.latestTs,
    values: {{
        zscore: z,
        wstd: wstd,
        flat: flat,
        anomaly: anomaly
    }}
}};"""


def numeric_filter(argument, operation, value):
    return {
        "argument": argument,
        "valueType": "NUMERIC",
        "operation": "AND",
        "predicates": [{
            "type": "NUMERIC",
            "operation": operation,
            "value": {"staticValue": value, "dynamicValueArgument": None},
        }],
    }


def alarm_condition(argument, operation, value):
    return {
        "condition": {
            "type": "SIMPLE",
            "expression": {"type": "SIMPLE", "filters": [numeric_filter(argument, operation, value)], "operation": "AND"},
            "schedule": None,
        },
        "alarmDetails": None,
        "dashboardId": None,
    }


def main():
    env = load_env(os.path.join(HERE, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    os.makedirs(DATA, exist_ok=True)

    # 1) cihaz profili: varsayılanın kopyası
    profile = tb.find_device_profile(PROFILE_NAME)
    if profile is None:
        default = tb.find_device_profile("default")
        body = copy.deepcopy(tb.req("GET", f"/api/deviceProfile/{default['id']['id']}"))
        for key in ("id", "createdTime", "tenantId"):
            body.pop(key, None)
        body["name"] = PROFILE_NAME
        body["default"] = False
        body["description"] = "Capstone: Kademe 0 anomali tespiti demo profili"
        profile = tb.req("POST", "/api/deviceProfile", body)
        print("cihaz profili oluşturuldu:", profile["id"]["id"])
    else:
        print("cihaz profili var:", profile["id"]["id"])
    profile_id = profile["id"]["id"]

    # 2) cihaz
    device = tb.find_device(DEVICE_NAME)
    if device is None:
        device = tb.req("POST", "/api/device", {
            "name": DEVICE_NAME,
            "label": "Capstone anomali demo sensörü",
            "deviceProfileId": {"entityType": "DEVICE_PROFILE", "id": profile_id},
        })
        print("cihaz oluşturuldu:", device["id"]["id"])
    else:
        print("cihaz var:", device["id"]["id"])
    device_id = device["id"]["id"]
    token = tb.device_token(device_id)
    with open(os.path.join(DATA, "device_token.local"), "w", encoding="utf-8") as fh:
        fh.write(token)

    # 3) calculated field'lar: aynı adlı eski kayıtları sil (4.3'te ALARM türü ayrı sorgulanır), yeniden oluştur
    seen_cf_ids = set()
    for suffix in ("", "&type=ALARM"):
        existing = tb.req("GET", f"/api/calculatedField/DEVICE_PROFILE/{profile_id}?pageSize=100&page=0{suffix}")["data"]
        for cf in existing:
            cf_id = cf["id"]["id"]
            if cf["name"] in (CF_SCORE, CF_ALARM) and cf_id not in seen_cf_ids:
                seen_cf_ids.add(cf_id)
                tb.req("DELETE", f"/api/calculatedField/{cf_id}")
                print("eski CF silindi:", cf["name"])

    entity = {"entityType": "DEVICE_PROFILE", "id": profile_id}
    debug = {"failuresEnabled": True, "allEnabled": False, "allEnabledUntil": 0}

    cf_score = tb.req("POST", "/api/calculatedField", {
        "type": "SCRIPT",
        "name": CF_SCORE,
        "entityId": entity,
        "debugSettings": debug,
        "configurationVersion": 0,
        "configuration": {
            "type": "SCRIPT",
            # 4.3'te TsRollingArgumentEntry.cleanupExpiredRecords() son örnek zamanı yerine
            # System.currentTimeMillis() - timeWindow kesimi kullandığından, geçmiş tarihli
            # (backfill) veri setlerinin düşmemesi için timeWindow geniş tutulur; pencere
            # boyutu doğrudan limit (61 ve 10 örnek) ile sınırlandırılır.
            "arguments": {
                "win": {"refEntityKey": {"key": "temperature", "type": "TS_ROLLING"},
                        "limit": WINDOW, "timeWindow": 3650 * 86400000},
                "last10": {"refEntityKey": {"key": "temperature", "type": "TS_ROLLING"},
                           "limit": SHORT, "timeWindow": 3650 * 86400000},
            },
            "expression": EXPRESSION,
            "output": {
                "type": "TIME_SERIES",
                "strategy": {"type": "IMMEDIATE", "ttl": 0, "saveTimeSeries": True,
                             "saveLatest": True, "sendWsUpdate": True, "processCfs": True},
            },
        },
    })
    print("CF 1 oluşturuldu:", cf_score["id"]["id"])

    cf_alarm = tb.req("POST", "/api/calculatedField", {
        "type": "ALARM",
        "name": CF_ALARM,
        "entityId": entity,
        "debugSettings": debug,
        "configurationVersion": 0,
        "configuration": {
            "type": "ALARM",
            "arguments": {"anomaly": {"refEntityKey": {"key": "anomaly", "type": "TS_LATEST"}}},
            "createRules": {"MAJOR": alarm_condition("anomaly", "GREATER", 0.5)},
            "clearRule": alarm_condition("anomaly", "LESS_OR_EQUAL", 0.5),
            "propagate": False,
            "propagateToOwner": False,
            "propagateToTenant": False,
            "propagateRelationTypes": None,
            "output": None,
        },
    })
    print("CF 2 (alarm) oluşturuldu:", cf_alarm["id"]["id"])

    ids = {"profile_id": profile_id, "device_id": device_id, "device_name": DEVICE_NAME,
           "cf_score_id": cf_score["id"]["id"], "cf_alarm_id": cf_alarm["id"]["id"],
           "params": {"window": WINDOW, "short": SHORT, "z_threshold": Z_THRESHOLD, "min_count": MIN_COUNT,
                      "std_floor": STD_FLOOR, "flat_std": FLAT_STD}}
    with open(os.path.join(DATA, "ids.json"), "w", encoding="utf-8") as fh:
        json.dump(ids, fh, indent=2)
    print("data/ids.json yazıldı")


if __name__ == "__main__":
    main()
