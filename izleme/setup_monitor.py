"""Faz 4 -- Platform izleme için ThingsBoard tarafını kurar (tekrar çalıştırılabilir):
  * Cihaz profili "capstone-platform-monitor" ve cihaz "tb-platform-monitor"
  * İki ALARM calculated field'ı (kod yazmadan): "Platform heap yüksek" (heap_used_pct > 85) ve
    "Kural motoru yavaş" (re_mean_ms > 1000)
  * Pano "Platform İzleme" (standart widget'lar)

Kullanım (WSL):  bash ../kampus/wsl-run.sh setup_monitor.py
"""
import argparse
import copy
import json
import os
import sys
import urllib.parse
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
KAMPUS = os.path.abspath(os.path.join(HERE, "..", "kampus"))
sys.path.insert(0, KAMPUS)
from tb_client import TB, load_env  # noqa: E402

PROFILE = "capstone-platform-monitor"
DEVICE = "tb-platform-monitor"
DASHBOARD = "Platform İzleme"
COLORS = ["#1976d2", "#e53935", "#2e7d32", "#f9a825", "#6a1b9a", "#00838f"]
ALARMS = [  # (cf adı, anahtar, eşik, önem derecesi)
    ("Platform heap yüksek", "heap_used_pct", 85.0, "MAJOR"),
    ("Kural motoru yavaş", "re_mean_ms", 1000.0, "CRITICAL"),
]


def uid():
    return str(uuid.uuid4())


def numeric_condition(argument, operation, value):
    return {"condition": {"type": "SIMPLE", "schedule": None,
                          "expression": {"type": "SIMPLE", "operation": "AND", "filters": [{
                              "argument": argument, "valueType": "NUMERIC", "operation": "AND",
                              "predicates": [{"type": "NUMERIC", "operation": operation,
                                              "value": {"staticValue": value, "dynamicValueArgument": None}}]}]}},
            "alarmDetails": None, "dashboardId": None}


def data_key(name, label, color):
    return {"name": name, "type": "timeseries", "label": label, "color": color, "settings": {}, "_hash": 0.5}


def get_type(tb, fqn):
    t = tb.req("GET", f"/api/widgetType?fqn={fqn}")
    return json.loads(t["descriptor"]["defaultConfig"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--window-min", type=int, default=15, help="pano zaman penceresi (dk)")
    ap.add_argument("--agg-ms", type=int, default=0, help="0 = ham veri; >0 = bu aralıkta ortalama")
    args = ap.parse_args()
    win_ms = args.window_min * 60000
    agg = {"type": "AVG", "limit": 2000} if args.agg_ms else {"type": "NONE", "limit": 2000}
    interval = args.agg_ms or 5000
    env = load_env(os.path.join(KAMPUS, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)

    # 1) profil + cihaz
    profile = tb.find_device_profile(PROFILE)
    if profile is None:
        default = tb.find_device_profile("default")
        body = copy.deepcopy(tb.req("GET", f"/api/deviceProfile/{default['id']['id']}"))
        for key in ("id", "createdTime", "tenantId"):
            body.pop(key, None)
        body.update({"name": PROFILE, "default": False, "description": "Capstone Faz 4: platform izleme cihazı"})
        profile = tb.req("POST", "/api/deviceProfile", body)
        print("cihaz profili oluşturuldu")
    pid = profile["id"]["id"]
    device = tb.find_device(DEVICE)
    if device is None:
        device = tb.req("POST", "/api/device", {"name": DEVICE, "label": "ThingsBoard platform izleyici",
                                                "deviceProfileId": {"entityType": "DEVICE_PROFILE", "id": pid}})
        print("cihaz oluşturuldu")
    did = device["id"]["id"]
    with open(os.path.join(HERE, "data", "monitor_token.local"), "w", encoding="utf-8") as fh:
        fh.write(tb.device_token(did))

    # 2) alarm calculated field'ları (profil düzeyinde)
    entity = {"entityType": "DEVICE_PROFILE", "id": pid}
    names = [a[0] for a in ALARMS]
    for suffix in ("", "&type=ALARM"):       # varsayılan liste ALARM türünü göstermiyor; türü açıkça iste
        try:
            existing = tb.req("GET", f"/api/calculatedField/DEVICE_PROFILE/{pid}?pageSize=100&page=0{suffix}")["data"]
        except RuntimeError:
            existing = []
        for cf in existing:
            if cf["name"] in names:
                tb.req("DELETE", f"/api/calculatedField/{cf['id']['id']}")
    for name, key, threshold, severity in ALARMS:
        try:
            tb.req("POST", "/api/calculatedField", {
                "type": "ALARM", "name": name, "entityId": entity, "configurationVersion": 0,
                "debugSettings": {"failuresEnabled": True, "allEnabled": False, "allEnabledUntil": 0},
                "configuration": {
                    "type": "ALARM", "arguments": {"v": {"refEntityKey": {"key": key, "type": "TS_LATEST"}}},
                    "createRules": {severity: numeric_condition("v", "GREATER", threshold)},
                    "clearRule": numeric_condition("v", "LESS_OR_EQUAL", threshold),
                    "propagate": False, "propagateToOwner": False, "propagateToTenant": False,
                    "propagateRelationTypes": None, "output": None}})
            print(f"alarm CF: {name} ({key} > {threshold}, {severity})")
        except RuntimeError as err:
            if "already exists" not in str(err):
                raise
            print(f"alarm CF zaten var: {name}")

    # 3) pano
    alias_id = uid()
    aliases = {alias_id: {"id": alias_id, "alias": "Platform izleyici",
                          "filter": {"type": "singleEntity", "resolveMultiple": False,
                                     "singleEntity": {"entityType": "DEVICE", "id": did}}}}
    widgets, layout = {}, {}

    def add(wtype, fqn, title, row, col, sx, sy, cfg):
        wid = uid()
        cfg = copy.deepcopy(cfg)
        cfg.update({"title": title, "showTitle": True})
        widgets[wid] = {"typeFullFqn": fqn, "type": wtype, "sizeX": sx, "sizeY": sy, "config": cfg, "row": row, "col": col, "id": wid}
        layout[wid] = {"sizeX": sx, "sizeY": sy, "row": row, "col": col}

    def ds(keys):
        return [{"type": "entity", "name": None, "entityAliasId": alias_id, "dataKeys": keys}]

    card = get_type(tb, "system.cards.value_card")
    for i, (key, title, units, icon) in enumerate([
            ("cpu_cores_used", "JVM çekirdek kullanımı", "çekirdek", "memory"),
            ("heap_used_pct", "Heap kullanımı", "%", "storage"),
            ("re_msgs_per_s", "Kural motoru verimi", "ileti/sn", "speed"),
            ("re_mean_ms", "Kural motoru ort. süre", "ms", "timer")]):
        cfg = copy.deepcopy(card)
        k = data_key(key, title, COLORS[0])
        k.update({"units": units, "decimals": 1})
        cfg["datasources"] = ds([k])
        cfg["units"], cfg["decimals"] = units, 1
        cfg.setdefault("settings", {}).update({"icon": icon, "showDate": True})
        add("latest", "system.cards.value_card", title, 0, i * 6, 6, 3, cfg)

    ts = get_type(tb, "system.charts.basic_timeseries")
    charts = [
        ("İşlemci: ThingsBoard JVM ve diğer süreçler (çekirdek)", [("cpu_cores_used", "ThingsBoard JVM", COLORS[0]), ("other_cores", "PostgreSQL ve diğer", COLORS[1])]),
        ("Kural motoru verimi (ileti/sn)", [("re_msgs_per_s", "başarılı", COLORS[2]), ("re_failed_per_s", "başarısız", COLORS[1])]),
        ("Kural motoru ortalama işleme süresi (ms)", [("re_mean_ms", "ms / ileti", COLORS[3])]),
        ("Heap (MB) ve GC duraklaması (ms/sn)", [("heap_used_mb", "heap MB", COLORS[0]), ("gc_pause_ms_per_s", "GC ms/sn", COLORS[1])]),
        ("Veritabanı bağlantı havuzu", [("db_pool_active", "etkin", COLORS[0]), ("db_pool_pending", "bekleyen", COLORS[1])]),
        ("Canlı iş parçacığı", [("threads_live", "iş parçacığı", COLORS[4])]),
    ]
    for i, (title, keys) in enumerate(charts):
        cfg = copy.deepcopy(ts)
        cfg["datasources"] = ds([data_key(n, lbl, c) for n, lbl, c in keys])
        cfg["timewindow"] = {"realtime": {"realtimeType": 0, "timewindowMs": win_ms, "interval": interval},
                             "aggregation": dict(agg)}
        add("timeseries", "system.charts.basic_timeseries", title, 3 + (i // 2) * 6, (i % 2) * 12, 12, 6, cfg)

    alarm_cfg = get_type(tb, "system.alarm_widgets.alarms_table")
    if "alarmSource" in alarm_cfg:
        alarm_cfg["alarmSource"] = {"type": "entity", "name": None, "entityAliasId": alias_id,
                                    "dataKeys": alarm_cfg["alarmSource"].get("dataKeys", [])}
    add("alarm", "system.alarm_widgets.alarms_table", "Platform alarmları", 21, 0, 24, 6, alarm_cfg)

    configuration = {
        "description": "Capstone Faz 4: ThingsBoard'un kendi sağlığı (Prometheus metriklerinden)",
        "widgets": widgets,
        "states": {"default": {"name": DASHBOARD, "root": True, "layouts": {"main": {
            "widgets": layout,
            "gridSettings": {"backgroundColor": "#eeeeee", "columns": 24, "margin": 10, "outerMargin": True, "backgroundSizeMode": "100%"}}}}},
        "entityAliases": aliases, "filters": {},
        "timewindow": {"displayValue": "", "selectedTab": 0,
                       "realtime": {"realtimeType": 0, "timewindowMs": win_ms, "interval": interval},
                       "aggregation": dict(agg)},
        "settings": {"stateControllerId": "entity", "showTitle": True, "showDashboardsSelect": True, "showEntitiesSelect": True,
                     "showDashboardTimewindow": True, "showDashboardExport": True, "toolbarAlwaysOpen": True},
    }
    dashes = tb.req("GET", "/api/tenant/dashboards?pageSize=100&page=0&textSearch=" + urllib.parse.quote(DASHBOARD))["data"]
    old = next((d for d in dashes if d["title"] == DASHBOARD), None)
    if old:
        full = tb.req("GET", f"/api/dashboard/{old['id']['id']}")
        full["configuration"] = configuration
        dash = tb.req("POST", "/api/dashboard", full)
    else:
        dash = tb.req("POST", "/api/dashboard", {"title": DASHBOARD, "configuration": configuration})
    with open(os.path.join(HERE, "data", "ids_monitor.json"), "w", encoding="utf-8") as fh:
        json.dump({"profile_id": pid, "device_id": did, "dashboard_id": dash["id"]["id"]}, fh, indent=2)
    print("pano hazır:", dash["id"]["id"], f"({len(widgets)} widget) -> /dashboards/{dash['id']['id']}")


if __name__ == "__main__":
    main()
