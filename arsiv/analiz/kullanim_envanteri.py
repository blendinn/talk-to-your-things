#!/usr/bin/env python3
"""Kullanım envanteri (Görev C2).

Çalışan taban platform 4.3 örneğinden yalnızca REST ile okuma yapar ve şunları sayar:
  - kural zincirlerindeki düğüm türleri,
  - panolardaki widget paketleri ve widget türleri,
  - calculated field (CF) türleri (ALARM için ?type=ALARM gerekir),
  - alarm kuralı sayısı (cihaz profili alarm kuralları + ALARM türü CF),
  - cihaz profillerindeki aktarım protokolleri ve cihaz başına aktarım türü,
  - OTA paketleri, sürüm kontrolü ayarı, ağ geçidi cihazları, uç (edge) örnekleri, bildirim ve AI modelleri.
Sonucu `analiz/kullanim-envanteri.md` dosyasına (Türkçe, ham sayılar + karar tablosu) yazar.

Tekrar çalıştırılabilir; yalnızca GET isteği gönderir, hiçbir şeyi değiştirmez.
Kimlik bilgisi: faz1/config.local.env (ttyt_client.load_env ile, diğer betiklerle aynı yöntem).

Kullanım (WSL): python3 analiz/kullanim_envanteri.py [--out yol.md] [--json yol.json]
"""
import argparse
import collections
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "faz1"))
import ttyt_client  # noqa: E402

PAGE = 100


def pages(tb, path, extra=""):
    """Sayfalı uç noktanın tüm kayıtlarını döndürür."""
    out, page = [], 0
    sep = "&" if "?" in path else "?"
    while True:
        reply = tb.req("GET", f"{path}{sep}pageSize={PAGE}&page={page}{extra}")
        out.extend(reply.get("data", []))
        if not reply.get("hasNext"):
            return out
        page += 1


def try_get(tb, path):
    """(değer, hata) döndürür; yetki/yok durumlarında hata metni verir."""
    try:
        return tb.req("GET", path), None
    except RuntimeError as err:
        return None, str(err)[:160]


def ctr_rows(counter):
    return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))


# --- toplayıcılar -------------------------------------------------------------
def rule_chain_nodes(tb):
    chains = pages(tb, "/api/ruleChains", "&type=CORE")
    edge_chains = []
    try:
        edge_chains = pages(tb, "/api/ruleChains", "&type=EDGE")
    except RuntimeError:
        pass
    nodes = collections.Counter()
    per_chain = {}
    for chain in chains:
        meta = tb.req("GET", f"/api/ruleChain/{chain['id']['id']}/metadata")
        types = [n["type"] for n in meta.get("nodes", [])]
        per_chain[chain["name"]] = len(types)
        nodes.update(t.rsplit(".", 1)[-1] + "  (" + t.rsplit(".", 1)[0].replace("org.thingsboard.rule.engine.", "") + ")"
                     for t in types)
    return {"zincir": len(chains), "edge_zinciri": len(edge_chains), "edge_zinciri_adlari": [c["name"] for c in edge_chains], "dugum_toplam": sum(per_chain.values()),
            "dugum_turleri": nodes, "zincir_dugum_sayisi": per_chain}


def dashboards(tb):
    items = pages(tb, "/api/tenant/dashboards")
    bundles, types, total = collections.Counter(), collections.Counter(), 0
    for item in items:
        dash = tb.req("GET", f"/api/dashboard/{item['id']['id']}")
        widgets = (dash.get("configuration") or {}).get("widgets") or {}
        values = widgets.values() if isinstance(widgets, dict) else widgets
        for widget in values:
            fqn = widget.get("typeFullFqn") or widget.get("bundleAlias", "") + "." + widget.get("typeAlias", "")
            total += 1
            types[fqn] += 1
            parts = fqn.split(".")
            # system.cards.value_card -> paket "system.cards"; tenant.x.y -> "tenant.x"
            bundles[".".join(parts[:2]) if len(parts) >= 3 else (parts[0] or "?")] += 1
    return {"pano": len(items), "widget_toplam": total, "paketler": bundles, "turler": types,
            "pano_adlari": sorted(i["name"] for i in items)}


def calculated_fields(tb, devices, assets, device_profiles, asset_profiles):
    """CF türleri: varlık ve profil başına tarar (ALARM için &type=ALARM gerekir).

    Not: 4.3'te GET /api/calculatedFields (genel liste) `type` parametresini yok sayıp
    ALARM dışı CF'leri döndürür; bu yüzden genel liste kullanılmaz.
    """
    by_type, per_entity = collections.Counter(), collections.Counter()
    seen = set()
    entity_sets = [("DEVICE", devices), ("ASSET", assets),
                   ("DEVICE_PROFILE", device_profiles), ("ASSET_PROFILE", asset_profiles)]
    for etype, entities in entity_sets:
        for ent in entities:
            for extra in ("", "&type=ALARM"):
                reply, _ = try_get(tb, f"/api/calculatedField/{etype}/{ent['id']['id']}?pageSize=100&page=0{extra}")
                for cf in (reply or {}).get("data", []):
                    cid = cf["id"]["id"]
                    if cid in seen:
                        continue
                    seen.add(cid)
                    by_type[cf.get("type", "?")] += 1
                    per_entity[f"{etype}: {ent.get('name', '?')} / {cf.get('name', '?')} ({cf.get('type', '?')})"] += 1
    return {"turler": by_type, "liste": sorted(per_entity),
            "kaynak": "GET /api/calculatedField/{entityType}/{id}, varlık ve profil başına (ALARM için &type=ALARM)"}

def device_profiles_info(tb, devices):
    profiles = pages(tb, "/api/deviceProfiles")
    transport = collections.Counter()
    prov = collections.Counter()
    alarm_rules = 0
    alarm_rule_profiles = 0
    ota = []
    nondefault_transport = []
    for prof in profiles:
        ttype = prof.get("transportType", "?")
        transport[ttype] += 1
        prov[prof.get("provisionType", "?")] += 1
        cfg = (prof.get("profileData") or {})
        alarms = cfg.get("alarms") or []
        alarm_rules += len(alarms)
        alarm_rule_profiles += 1 if alarms else 0
        if prof.get("firmwareId") or prof.get("softwareId"):
            ota.append(prof["name"])
        if ttype not in ("DEFAULT", "MQTT", "HTTP"):
            nondefault_transport.append(f"{prof['name']} ({ttype})")
        tcfg = (cfg.get("transportConfiguration") or {}).get("type", "")
        if tcfg and tcfg not in ("DEFAULT", "MQTT"):
            nondefault_transport.append(f"{prof['name']} (transportConfiguration={tcfg})")
    dev_transport = collections.Counter()
    dev_credentials = collections.Counter()
    gateways = []
    dev_ota = 0
    for dev in devices:
        dtype = ((dev.get("deviceData") or {}).get("transportConfiguration") or {}).get("type", "DEFAULT")
        dev_transport[dtype] += 1
        if dev.get("firmwareId") or dev.get("softwareId"):
            dev_ota += 1
        info = dev.get("additionalInfo") or {}
        if info.get("gateway"):
            gateways.append(dev["name"])
    for dev in devices:
        # kimlik türü tek tek sorulmaz (200+ cihaz); yalnızca aktarım türü sayılır
        break
    return {"profil": len(profiles), "aktarim": transport, "provision": prov,
            "alarm_kurali_profil": alarm_rules, "alarm_kurali_profil_sayisi": alarm_rule_profiles,
            "profil_ota": ota, "cihaz_ota": dev_ota, "cihaz_aktarim": dev_transport,
            "ag_gecidi": gateways, "varsayilan_disi": sorted(set(nondefault_transport)),
            "profil_adlari": sorted(p["name"] for p in profiles)}


def misc(tb):
    out = {}
    ota = pages(tb, "/api/otaPackages")
    out["ota_paketi"] = len(ota)
    repo, err = try_get(tb, "/api/admin/repositorySettings")
    out["surum_kontrolu"] = ("yapılandırılmış" if repo else ("yok" if err and "404" in err else "yok/okunamadı")) \
        if True else ""
    if repo and not (repo.get("repositoryUri") or "").strip():
        out["surum_kontrolu"] = "yok (boş ayar)"
    try:
        out["edge_sayisi"] = len(pages(tb, "/api/tenant/edges"))
    except RuntimeError as err2:
        out["edge_sayisi"] = f"okunamadı: {str(err2)[:80]}"
    for key, path in (("bildirim_kurali", "/api/notification/rules"),
                      ("bildirim_hedefi", "/api/notification/targets"),
                      ("bildirim_sablonu", "/api/notification/templates?notificationTypes=ALARM")):
        try:
            out[key] = len(pages(tb, path))
        except RuntimeError as err2:
            out[key] = f"okunamadı: {str(err2)[:80]}"
    try:
        out["ai_modeli"] = len(pages(tb, "/api/ai/model"))
    except RuntimeError as err2:
        out["ai_modeli"] = f"okunamadı: {str(err2)[:80]}"
    mob, err3 = try_get(tb, "/api/mobile/app?pageSize=100&page=0")
    out["mobil_uygulama"] = len(mob["data"]) if mob else f"okunamadı (yalnız sistem yöneticisi): {err3}"
    out["ilgili_kural_zinciri_edge_sablonu"] = None
    return out


# --- karar mantığı ------------------------------------------------------------
def decide(inv):
    """Ön envanter tablosunu ölçülen sayılarla doğrular."""
    nodes = inv["kural"]["dugum_turleri"]
    node_names = " ".join(nodes)
    cf = inv["cf"]["turler"]
    prof = inv["profil"]
    misc_ = inv["diger"]

    def zero(v):
        return isinstance(v, int) and v == 0

    prof_transport = {k for k in prof["aktarim"] if k not in ("DEFAULT", "MQTT")}
    dev_transport = {k for k in prof["cihaz_aktarim"] if k not in ("DEFAULT", "MQTT")}
    rows = []

    def row(oz, kanit, karar, gerekce):
        rows.append((oz, kanit, karar, gerekce))

    coap = [x for x in prof_transport | dev_transport if x == "COAP"] or [x for x in prof["varsayilan_disi"] if "COAP" in x]
    lwm2m = [x for x in prof_transport | dev_transport if x == "LWM2M"] or [x for x in prof["varsayilan_disi"] if "LWM2M" in x]
    snmp = [x for x in prof_transport | dev_transport if x == "SNMP"] or [x for x in prof["varsayilan_disi"] if "SNMP" in x]
    for name, hit, env in (("CoAP", coap, "COAP_ENABLED=false, COAP_SERVER_ENABLED=false"), ("LwM2M", lwm2m, "LWM2M_ENABLED=false"),
                           ("SNMP", snmp, "SNMP_ENABLED=false")):
        row(f"{name} aktarımı", f"bu aktarımı kullanan profil/cihaz: {len(hit)}",
            "KAPATILACAK" if not hit else "AÇIK KALACAK (kullanılıyor)", env if not hit else "profil/cihaz bu aktarımı kullanıyor")
    edges = misc_["edge_sayisi"]
    row("Edge (uç örnekler)", f"edge sayısı: {edges}; EDGE türü kural zinciri: {inv['kural']['edge_zinciri']} (adlar: {', '.join(inv['kural']['edge_zinciri_adlari']) or '-'})",
        "KAPATILACAK" if zero(edges) else "AÇIK KALACAK", "EDGES_ENABLED=false")
    ota_used = misc_["ota_paketi"] or len(prof["profil_ota"]) or prof["cihaz_ota"]
    row("OTA güncellemeleri", f"paket: {misc_['ota_paketi']}, OTA atanmış profil: {len(prof['profil_ota'])}, cihaz: {prof['cihaz_ota']}",
        "MENÜDEN GİZLENECEK" if not ota_used else "AÇIK KALACAK", "menü: Gelişmiş özellikler > OTA güncellemeleri")
    row("Sürüm kontrolü (git)", f"ayar: {misc_['surum_kontrolu']}",
        "MENÜDEN GİZLENECEK" if str(misc_["surum_kontrolu"]).startswith("yok") else "AÇIK KALACAK",
        "menü: Gelişmiş özellikler > Sürüm kontrolü")
    mob = misc_["mobil_uygulama"]
    row("Mobil uygulama merkezi", f"mobil uygulama kaydı: {mob if isinstance(mob, int) else 'okunamadı (kiracıda yok, yalnız sistem yöneticisi)'}",
        "MENÜDEN GİZLENECEK" if (mob == 0 or not isinstance(mob, int)) else "AÇIK KALACAK", "menü: Mobil uygulama merkezi")
    gw = len(prof["ag_gecidi"])
    row("Ağ geçitleri", f"ağ geçidi işaretli cihaz: {gw}",
        "MENÜDEN GİZLENECEK" if gw == 0 else "AÇIK KALACAK", "menü: Ağ geçitleri")
    for t, ad in (("GEOFENCING", "Geofencing CF türü"), ("PROPAGATION", "Propagation CF türü")):
        n = cf.get(t, 0)
        row(ad, f"{t} türü CF sayısı: {n}", "MENÜDEN GİZLENECEK" if n == 0 else "AÇIK KALACAK",
            f"CF tür seçicisinden {t} çıkarılır")
    ai_nodes = [n for n in nodes if n.startswith("TbAiNode") or "AiNode" in n]
    row("AI models ayarı ve AI request düğümü",
        f"AI modeli: {misc_['ai_modeli']}, AI düğümü kullanan: {len(ai_nodes)}",
        "AÇIK KALACAK (G3'te kullanılabilir)", "gizlenmez")
    row("Bildirim merkezi", f"kural: {misc_['bildirim_kurali']}, hedef: {misc_['bildirim_hedefi']}",
        "AÇIK KALACAK", "gizlenmez")
    used = [("HTTP/MQTT aktarımı", "cihaz aktarım türü: " + ", ".join(f"{k}={v}" for k, v in ctr_rows(prof["cihaz_aktarim"]))),
            ("Kendi kural düğümlerimiz", "AnomalyDetectionNode / TelegramNode zincirlerde: "
             + ("var" if "AnomalyDetectionNode" in node_names or "TelegramNode" in node_names else "YOK")),
            ("Calculated fields", ", ".join(f"{k}={v}" for k, v in ctr_rows(cf)) or "yok")]
    for ad, kanit in used:
        row(ad, kanit, "AÇIK KALACAK (kullanılıyor)", "gizlenmez")
    return rows


# --- çıktı ----------------------------------------------------------------
def table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c).replace("|", "\\|") for c in r) + " |")
    return "\n".join(out)


def render(inv, rows):
    now = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %z")
    k, d, c, p, m = inv["kural"], inv["pano"], inv["cf"], inv["profil"], inv["diger"]
    L = []
    L.append("# Kullanım envanteri (Görev C2)")
    L.append("")
    L.append(f"Üretildi: {now} · Kaynak: çalışan taban platform ({inv['surum']}) REST API'si, yalnızca okuma · "
             "Betik: `analiz/kullanim_envanteri.py` (tekrar çalıştırılabilir).")
    L.append("")
    L.append("## Karar tablosu (ön envanter doğrulandı)")
    L.append("")
    L.append(table(["Özellik", "Ölçülen kanıt", "Karar", "Not"], rows))
    L.append("")
    L.append("## Ham sayılar")
    L.append("")
    L.append("### Varlıklar")
    L.append("")
    L.append(table(["Ölçü", "Sayı"], [
        ("Cihaz", inv["cihaz_sayisi"]), ("Varlık (asset)", inv["varlik_sayisi"]),
        ("Cihaz profili", p["profil"]), ("Pano", d["pano"]), ("Kural zinciri (CORE)", k["zincir"]),
        ("Kural zinciri (EDGE)", k["edge_zinciri"]), ("Kural düğümü (toplam)", k["dugum_toplam"]),
        ("Widget (toplam)", d["widget_toplam"]), ("OTA paketi", m["ota_paketi"]),
        ("Edge örneği", m["edge_sayisi"]), ("Ağ geçidi cihazı", len(p["ag_gecidi"])),
        ("AI modeli", m["ai_modeli"]), ("Bildirim kuralı", m["bildirim_kurali"]),
        ("Bildirim hedefi", m["bildirim_hedefi"]),
    ]))
    L.append("")
    L.append("### Kural zincirlerindeki düğüm türleri")
    L.append("")
    L.append(table(["Düğüm türü (paket)", "Adet"], ctr_rows(k["dugum_turleri"])))
    L.append("")
    L.append("Zincir başına düğüm sayısı: " + ", ".join(f"{a}={b}" for a, b in sorted(k["zincir_dugum_sayisi"].items())))
    L.append("")
    L.append("### Panolardaki widget paketleri")
    L.append("")
    L.append(table(["Widget paketi", "Adet"], ctr_rows(d["paketler"])) if d["paketler"] else "Panolarda widget yok.")
    L.append("")
    L.append("Widget türleri: " + (", ".join(f"`{a}`×{b}" for a, b in ctr_rows(d["turler"])) or "yok"))
    L.append("")
    L.append("Panolar: " + (", ".join(d["pano_adlari"]) or "yok"))
    L.append("")
    L.append("### Calculated field türleri")
    L.append("")
    L.append(table(["CF türü", "Adet"], ctr_rows(c["turler"])) if c["turler"] else "CF yok.")
    L.append("")
    L.append(f"Toplama yöntemi: {c['kaynak']}")
    L.append("")
    L.append("CF listesi: " + "; ".join(c["liste"]))
    L.append("")
    L.append("### Alarm kuralları")
    L.append("")
    L.append(table(["Kaynak", "Sayı"], [
        ("Cihaz profili alarm kuralı (profileData.alarms)", p["alarm_kurali_profil"]),
        ("ALARM türü calculated field", c["turler"].get("ALARM", 0)),
        ("Toplam", p["alarm_kurali_profil"] + c["turler"].get("ALARM", 0)),
    ]))
    L.append("")
    L.append("### Aktarım protokolleri")
    L.append("")
    L.append("Cihaz profillerinde `transportType`: " + (", ".join(f"{a}={b}" for a, b in ctr_rows(p["aktarim"])) or "-"))
    L.append("")
    L.append("Cihazlarda aktarım yapılandırma türü: " + (", ".join(f"{a}={b}" for a, b in ctr_rows(p["cihaz_aktarim"])) or "-"))
    L.append("")
    L.append("Varsayılan/MQTT dışı aktarım kullanan profil ya da cihaz: "
             + (", ".join(p["varsayilan_disi"]) or "yok"))
    L.append("")
    L.append("Cihaz profilleri: " + ", ".join(p["profil_adlari"]))
    L.append("")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=os.path.join(HERE, "kullanim-envanteri.md"))
    ap.add_argument("--json", default="")
    args = ap.parse_args()

    env = ttyt_client.load_env(os.path.join(ROOT, "faz1", "config.local.env"))
    tb = ttyt_client.TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])

    devices = pages(tb, "/api/tenant/devices")
    assets = pages(tb, "/api/tenant/assets")
    dprofiles = pages(tb, "/api/deviceProfiles")
    try:
        aprofiles = pages(tb, "/api/assetProfiles")
    except RuntimeError:
        aprofiles = []
    # cihaz listesi deviceData taşımayabilir: aktarım türü için profil listesindeki bilgiye de bak
    inv = {
        "surum": "4.3.x",
        "cihaz_sayisi": len(devices), "varlik_sayisi": len(assets),
        "kural": rule_chain_nodes(tb),
        "pano": dashboards(tb),
        "cf": calculated_fields(tb, devices, assets, dprofiles, aprofiles),
        "profil": device_profiles_info(tb, devices),
        "diger": misc(tb),
    }
    rows = decide(inv)
    md = render(inv, rows)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(md)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(inv, fh, ensure_ascii=False, indent=2, default=dict)
    print(md)
    print(f"Yazıldı: {args.out}")


if __name__ == "__main__":
    main()
