"""Faz 3 & G1 -- Özel widget'ları, widget paketini ve kampüs panolarını REST ile kurar (tekrar çalıştırılabilir).

  * Özel widget 1: "Anomali zaman çizgisi" (widgets/anomaly_timeline.js) -> FQN: tenant.capstone_anomaly_timeline
  * Özel widget 2: "Sor — Doğal Dil Sorgu Paneli" (widgets/sor_widget.js) -> FQN: tenant.ttyt_sor_widget
  * Özel widget 3: "Ara — AI arama" (widgets/ara_widget.js) -> FQN: tenant.ttyt_ara_widget
  * Paket        : "Capstone Akıllı Kampüs"
  * Pano         : "Akıllı Kampüs" ve ana pano "Kampüs Özeti" (D1)

Kullanım (WSL):  bash ../kampus/wsl-run.sh setup_dashboard.py
"""
import copy
import csv
import json
import os
import sys
import urllib.parse
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ttyt_client import TB, load_env  # noqa: E402
import campus_common as cc  # noqa: E402

WIDGET_FQN = "capstone_anomaly_timeline"
SOR_WIDGET_FQN = "ttyt_sor_widget"
ARA_WIDGET_FQN = "ttyt_ara_widget"
BUNDLE_TITLE = "Capstone Akıllı Kampüs"
DASHBOARD_TITLE = "Akıllı Kampüs"
D1_DASHBOARD_TITLE = "Kampüs Özeti"
COLORS = ["#1976d2", "#2e7d32", "#e53935", "#f9a825", "#6a1b9a", "#00838f"]


def uid():
    return str(uuid.uuid4())


def data_key(name, label, color):
    return {"name": name, "type": "timeseries", "label": label, "color": color, "settings": {}, "_hash": 0.5}


def entity_ds(alias_id, keys):
    return {"type": "entity", "name": None, "entityAliasId": alias_id, "dataKeys": keys}


def get_type(tb, full_fqn):
    t = tb.req("GET", f"/api/widgetType?fqn={full_fqn}")
    return t, json.loads(t["descriptor"]["defaultConfig"])


def upsert_widget_type(tb, fqn, name, description, tags, descriptor):
    body = {
        "fqn": fqn,
        "name": name,
        "deprecated": False,
        "description": description,
        "tags": tags,
        "descriptor": descriptor,
    }
    existing = None
    try:
        existing = tb.req("GET", f"/api/widgetType?fqn=tenant.{fqn}")
    except RuntimeError:
        pass
    if existing:
        body["id"] = existing["id"]
        body["createdTime"] = existing.get("createdTime")
        body["tenantId"] = existing.get("tenantId")
    created = tb.req("POST", "/api/widgetType", body)
    full = f"tenant.{created['fqn']}" if not created["fqn"].startswith(("tenant.", "system.")) else created["fqn"]
    print("özel widget kaydedildi:", created["fqn"], "-> tam FQN:", full)
    return full


def setup_home_dashboard(tb, widgets, base_configuration, aliases, ara_full_fqn):
    """D1 "Kampüs Özeti": ana panodan seçilen widget'lar + bina/cihaz özeti, açık alarm sayısı ve AI arama.

    Kiracının ana panosu olarak atanır (tekrar çalıştırılabilir).
    """
    picked, layout = {}, {}

    def put(widget, row, col, sx, sy):
        w = copy.deepcopy(widget)
        w.update({"id": uid(), "row": row, "col": col, "sizeX": sx, "sizeY": sy})
        picked[w["id"]] = w
        layout[w["id"]] = {"sizeX": sx, "sizeY": sy, "row": row, "col": col}

    def add_new(widget_type, full, title, row, col, sx, sy, cfg):
        cfg = copy.deepcopy(cfg)
        cfg.update({"title": title, "showTitle": True})
        put({"typeFullFqn": full, "type": widget_type, "config": cfg}, row, col, sx, sy)

    by_title = {w["config"]["title"]: w for w in widgets.values()}

    # Üst şerit: pano başlığı + AI arama çubuğu (sonuçlar açılır pencerede)
    put({"typeFullFqn": ara_full_fqn, "type": "static", "config": {
        "datasources": [], "timewindow": {}, "settings": {}, "title": "Ara — AI arama", "showTitle": False,
        "dropShadow": False, "enableFullscreen": False, "backgroundColor": "transparent",
        "color": "rgba(0, 0, 0, 0.87)", "padding": "0px"}}, 0, 0, 24, 2)

    _, cfg_count = get_type(tb, "system.alarm_count")
    cfg_count["datasources"] = [{"type": "alarmCount", "name": "", "alarmFilterConfig": {"statusList": ["ACTIVE"]},
                                 "dataKeys": [{"name": "count", "type": "count", "label": "Açık alarm", "color": COLORS[2], "settings": {}, "_hash": 0.5}]}]
    add_new("latest", "system.alarm_count", "Açık alarm sayısı", 2, 0, 5, 6, cfg_count)

    _, cfg_tbl = get_type(tb, "system.cards.entities_table")
    cfg_tbl["datasources"] = [entity_ds(aliases["devices"]["id"], [
        data_key("temperature", "Sıcaklık (°C)", COLORS[0]), data_key("power_kw", "Güç (kW)", COLORS[1]),
        data_key("flow_lpm", "Su (L/dk)", COLORS[5])])]
    cfg_tbl.setdefault("settings", {}).update({"entitiesTitle": "Cihazların son değerleri", "displayEntityName": True,
                                               "entityNameColumnTitle": "Cihaz", "displayEntityType": False})
    add_new("latest", "system.cards.entities_table", "Cihazların son değerleri", 2, 5, 9, 6, cfg_tbl)

    # shortcut: bina toplam CF'leri yalnızca canlı veride güncellenir; dondurulmuş kampüs verisinde sayaçlar doğrudan çizilir.
    _, cfg_pw = get_type(tb, "system.charts.basic_timeseries")
    cfg_pw["datasources"] = [entity_ds(aliases["meters"]["id"], [data_key("power_kw", "${entityName}", COLORS[0])])]
    add_new("timeseries", "system.charts.basic_timeseries", "Enerji sayaçları: güç (kW)", 2, 14, 10, 6, cfg_pw)

    put(by_title["Sor — Doğal Dil Sorgu Paneli"], 8, 0, 24, 8)

    for col, title in enumerate(["A-101: sıcaklık ve anomali (K1)", "A Blok: güç ve anomali (K1)", "A Blok: su akışı ve anomali (K1)"]):
        put(by_title[title], 16, col * 8, 8, 6)

    configuration = copy.deepcopy(base_configuration)
    configuration["description"] = "Talk to Your Things ana panosu"
    configuration["widgets"] = picked
    configuration["settings"]["showTitle"] = False  # başlık üst şeritte, aramanın yanında
    state = configuration["states"]["default"]
    state["name"] = D1_DASHBOARD_TITLE
    state["layouts"]["main"]["widgets"] = layout

    dash = upsert_dashboard(tb, D1_DASHBOARD_TITLE, configuration)
    tb.req("POST", "/api/tenant/dashboard/home/info",
           {"dashboardId": {"entityType": "DASHBOARD", "id": dash["id"]["id"]}, "hideDashboardToolbar": False})
    print("ana pano hazır:", "/dashboards/" + dash["id"]["id"], f"({len(picked)} widget)")
    return dash["id"]["id"]


def upsert_dashboard(tb, title, configuration):
    dashes = tb.req("GET", "/api/tenant/dashboards?pageSize=100&page=0&textSearch=" + urllib.parse.quote(title))["data"]
    old = next((d for d in dashes if d["title"] == title), None)
    if old:
        full = tb.req("GET", f"/api/dashboard/{old['id']['id']}")
        full["configuration"] = configuration
        return tb.req("POST", "/api/dashboard", full)
    return tb.req("POST", "/api/dashboard", {"title": title, "configuration": configuration})


def main():
    env = load_env(os.path.join(HERE, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids_campus.json"), encoding="utf-8") as fh:
        ids = json.load(fh)
    with open(os.path.join(HERE, "data", "samples.csv"), encoding="utf-8") as fh:
        ts = [int(r["ts_ms"]) for r in csv.DictReader(fh)]
    t0, t1 = min(ts), max(ts) + 600000

    # 1a) özel widget: Anomali zaman çizgisi
    with open(os.path.join(HERE, "widgets", "anomaly_timeline.js"), encoding="utf-8") as fh:
        script = fh.read()
    default_cfg = {"timewindow": {"realtime": {"timewindowMs": 86400000}}, "showTitle": True, "backgroundColor": "rgb(255, 255, 255)",
                   "color": "rgba(0, 0, 0, 0.87)", "padding": "8px", "settings": {}, "title": "Anomali zaman çizgisi",
                   "datasources": [{"type": "function", "name": "function", "dataKeys": [
                       {"name": "f(x)", "type": "function", "label": "Değer", "color": "#1976d2", "settings": {}, "_hash": 0.1,
                        "funcBody": "return 20 + 3 * Math.sin(time / 3600000);"},
                       {"name": "f(x)", "type": "function", "label": "Taban çizgisi", "color": "#2e7d32", "settings": {}, "_hash": 0.2,
                        "funcBody": "return 20 + 3 * Math.sin(time / 3600000);"},
                       {"name": "f(x)", "type": "function", "label": "Anomali", "color": "#e53935", "settings": {}, "_hash": 0.3,
                        "funcBody": "return Math.sin(time / 600000) > 0.97 ? 1 : 0;"}]}]}
    full_fqn = upsert_widget_type(
        tb,
        WIDGET_FQN,
        "Anomali zaman çizgisi",
        "Ölçüm, taban çizgisi ve anomali bayrağını (K1 çıktıları) birlikte gösterir.",
        ["capstone", "anomaly"],
        {"type": "timeseries", "sizeX": 8, "sizeY": 5, "resources": [], "templateHtml": "", "templateCss": "",
         "controllerScript": script, "defaultConfig": json.dumps(default_cfg)},
    )

    # 1b) özel widget: Sor (G1 doğal dil sorgu paneli)
    with open(os.path.join(HERE, "widgets", "sor_widget.js"), encoding="utf-8") as fh:
        sor_script = fh.read()
    sor_default_cfg = {
        "datasources": [],
        "timewindow": {},
        "showTitle": True,
        "backgroundColor": "rgb(255, 255, 255)",
        "color": "rgba(0, 0, 0, 0.87)",
        "padding": "4px",
        "settings": {},
        "title": "Sor — Doğal Dil Sorgu Paneli",
    }
    sor_full_fqn = upsert_widget_type(
        tb,
        SOR_WIDGET_FQN,
        "Sor — Doğal Dil Sorgu Paneli",
        "Yerel AI ile kampüs varlıklarını, K1 anomalilerini ve zaman serilerini salt okunur sorgular.",
        ["ttyt", "ai", "sor"],
        {"type": "static", "sizeX": 12, "sizeY": 6, "resources": [], "templateHtml": "", "templateCss": "",
         "controllerScript": sor_script, "defaultConfig": json.dumps(sor_default_cfg)},
    )

    # 1c) özel widget: Ara (G2 AI arama)
    with open(os.path.join(HERE, "widgets", "ara_widget.js"), encoding="utf-8") as fh:
        ara_script = fh.read()
    ara_full_fqn = upsert_widget_type(
        tb,
        ARA_WIDGET_FQN,
        "Ara — AI arama",
        "Doğal dil cümlesiyle cihaz ve varlık arar (salt okunur).",
        ["ttyt", "ai", "ara"],
        {"type": "static", "sizeX": 10, "sizeY": 6, "resources": [], "templateHtml": "", "templateCss": "",
         "controllerScript": ara_script, "defaultConfig": json.dumps({**sor_default_cfg, "title": "Ara — AI arama"})},
    )

    # paket (başarısız olursa pano yine de çalışır)
    try:
        bundles = tb.req("GET", "/api/widgetsBundles?pageSize=100&page=0&tenantOnly=true")["data"]
        bundle = next((b for b in bundles if b["title"] == BUNDLE_TITLE), None)
        if bundle is None:
            bundle = tb.req("POST", "/api/widgetsBundle", {"title": BUNDLE_TITLE, "description": "Talk to Your Things özel widget paketi"})
        tb.req("POST", f"/api/widgetsBundle/{bundle['id']['id']}/widgetTypeFqns", [full_fqn, sor_full_fqn, ara_full_fqn])
        print("widget paketi hazır:", BUNDLE_TITLE)
    except RuntimeError as err:
        print("  (paket oluşturulamadı, pano etkilenmez):", str(err)[:200])

    # 2) varlık takma adları
    def alias(name, flt):
        return {"id": uid(), "alias": name, "filter": flt}

    def single(entity_type, entity_id):
        return {"type": "singleEntity", "resolveMultiple": False, "singleEntity": {"entityType": entity_type, "id": entity_id}}

    aliases = {
        "campus": alias("Kampüs", single("ASSET", ids["campus_id"])),
        "buildings": alias("Binalar", {"type": "assetType", "resolveMultiple": True, "assetTypes": ["Building"], "assetNameFilter": ""}),
        "devices": alias("Kampüs cihazları", {"type": "deviceType", "resolveMultiple": True,
                                              "deviceTypes": list(cc.DEVICE_PROFILES), "deviceNameFilter": ""}),
        "meters": alias("Enerji sayaçları", {"type": "deviceType", "resolveMultiple": True,
                                            "deviceTypes": ["campus-energy-meter"], "deviceNameFilter": ""}),
        "env": alias("A-101 ortam sensörü", single("DEVICE", ids["devices"]["campus-a-101-env"])),
        "energy": alias("A Blok enerji sayacı", single("DEVICE", ids["devices"]["campus-a-energy"])),
        "water": alias("A Blok su sayacı", single("DEVICE", ids["devices"]["campus-a-water"])),
    }

    widgets, layout = {}, {}

    def add(widget_type, full, title, row, col, sx, sy, cfg):
        wid = uid()
        cfg = copy.deepcopy(cfg)
        cfg.update({"title": title, "showTitle": True})
        widgets[wid] = {"typeFullFqn": full, "type": widget_type, "sizeX": sx, "sizeY": sy, "config": cfg, "row": row, "col": col, "id": wid}
        layout[wid] = {"sizeX": sx, "sizeY": sy, "row": row, "col": col}

    # standart widget'lar
    t_card, cfg_card = get_type(tb, "system.cards.value_card")
    card_key = data_key("campus_power_kw", "Kampüs gücü", COLORS[0])
    card_key.update({"units": "kW", "decimals": 1})
    cfg_card["datasources"] = [entity_ds(aliases["campus"]["id"], [card_key])]
    cfg_card["units"], cfg_card["decimals"] = "kW", 1
    cfg_card.setdefault("settings", {}).update({"icon": "bolt", "showDate": True})
    add("latest", "system.cards.value_card", "Kampüs toplam güç (kW)", 0, 0, 6, 3, cfg_card)

    t_ts, cfg_ts = get_type(tb, "system.charts.basic_timeseries")
    cfg_b = copy.deepcopy(cfg_ts)
    cfg_b["datasources"] = [entity_ds(aliases["buildings"]["id"], [data_key("building_power_kw", "${entityName}", COLORS[0])])]
    add("timeseries", "system.charts.basic_timeseries", "Bina bazında güç (kW): toplam calculated field", 0, 6, 18, 6, cfg_b)

    # özel widget'lar
    cust = {"timewindow": {}, "settings": {}, "backgroundColor": "rgb(255, 255, 255)", "color": "rgba(0, 0, 0, 0.87)", "padding": "8px"}
    for key, al, title, row, col, keys in [
        ("env", "env", "A-101: sıcaklık ve anomali (K1)", 6, 0,
         [("temperature", "Sıcaklık (°C)", COLORS[0]), ("k1_temp_baseline", "taban çizgisi", COLORS[1]), ("k1_temp_anomaly", "anomali", COLORS[2])]),
        ("energy", "energy", "A Blok: güç ve anomali (K1)", 6, 12,
         [("power_kw", "Güç (kW)", COLORS[0]), ("k1_pwr_baseline", "taban çizgisi", COLORS[1]), ("k1_pwr_anomaly", "anomali", COLORS[2])]),
        ("water", "water", "A Blok: su akışı ve anomali (K1)", 12, 0,
         [("flow_lpm", "Akış (L/dk)", COLORS[0]), ("k1_flow_baseline", "taban çizgisi", COLORS[1]), ("k1_flow_anomaly", "anomali", COLORS[2])]),
    ]:
        cfg = copy.deepcopy(cust)
        cfg["datasources"] = [entity_ds(aliases[al]["id"], [data_key(n, lbl, c) for n, lbl, c in keys])]
        add("timeseries", full_fqn, title, row, col, 12, 6, cfg)

    t_al, cfg_al = get_type(tb, "system.alarm_widgets.alarms_table")
    if "alarmSource" in cfg_al:
        cfg_al["alarmSource"] = {"type": "entity", "name": None, "entityAliasId": aliases["devices"]["id"],
                                 "dataKeys": cfg_al["alarmSource"].get("dataKeys", [])}
    cfg_al.setdefault("settings", {})["alarmsTitle"] = "Kampüs alarmları"
    tr = {"createdTime": "Oluşma zamanı", "originator": "Kaynak", "type": "Tür", "severity": "Önem", "status": "Durum", "assignee": "Atanan"}
    for key in cfg_al.get("alarmSource", {}).get("dataKeys", []):
        key["label"] = tr.get(key.get("name"), key.get("label"))
    add("alarm", "system.alarm_widgets.alarms_table", "Kampüs alarmları", 12, 12, 12, 6, cfg_al)

    # Sor doğal dil sorgu paneli (G1)
    sor_cfg = copy.deepcopy(sor_default_cfg)
    add("static", sor_full_fqn, "Sor — Doğal Dil Sorgu Paneli", 18, 0, 24, 7, sor_cfg)

    configuration = {
        "description": "Capstone Faz 3: akıllı kampüs panosu",
        "widgets": widgets,
        "states": {"default": {"name": DASHBOARD_TITLE, "root": True, "layouts": {"main": {
            "widgets": layout,
            "gridSettings": {"backgroundColor": "#eeeeee", "columns": 24, "margin": 10, "outerMargin": True, "backgroundSizeMode": "100%"}}}}},
        "entityAliases": {a["id"]: a for a in aliases.values()},
        "filters": {},
        "timewindow": {"displayValue": "", "selectedTab": 1, "realtime": {"realtimeType": 1, "timewindowMs": 86400000, "interval": 600000},
                       "history": {"historyType": 1, "fixedTimewindow": {"startTimeMs": t0, "endTimeMs": t1}, "interval": 600000},
                       "aggregation": {"type": "NONE", "limit": 50000}},
        "settings": {"stateControllerId": "entity", "showTitle": True, "showDashboardsSelect": True, "showEntitiesSelect": True,
                     "showDashboardTimewindow": True, "showDashboardExport": True, "toolbarAlwaysOpen": True},
    }
    dash = upsert_dashboard(tb, DASHBOARD_TITLE, configuration)
    ids["dashboard_id"], ids["widget_fqn"], ids["sor_widget_fqn"] = dash["id"]["id"], full_fqn, sor_full_fqn
    with open(os.path.join(HERE, "data", "ids_campus.json"), "w", encoding="utf-8") as fh:
        json.dump(ids, fh, indent=2)
    setup_home_dashboard(tb, widgets, configuration, aliases, ara_full_fqn)
    print("pano hazır:", dash["id"]["id"], f"({len(widgets)} widget)")
    print("adres: /dashboards/" + dash["id"]["id"])


if __name__ == "__main__":
    main()
