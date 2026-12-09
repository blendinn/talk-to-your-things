"""Faz 3 -- Geçmiş tarihli (backfill) veride bina ve kampüs toplamlarını sayaç verisinden hesaplayıp yazar.

Neden: aggregation CF'si yalnızca canlı akışta çalışır; geçmiş veriyi yeniden işleme ucu (`reprocess`) ThingsBoard
4.4'te var, 4.3'te yok. Bu betik aynı hesabı (SUM, aynı zaman damgasındaki sayaçlar) Python'da yapar:
  bina:   building_power_kw = Σ power_kw (bina enerji sayaçları), building_flow_lpm = Σ flow_lpm (su sayaçları)
  kampüs: campus_power_kw   = Σ building_power_kw
Bir zaman damgasında binanın sayaçlarından biri eksikse o an yazılmaz.

--delete-stale: son sayaç verisinden SONRA kalan toplam noktalarını siler (CF açılışında yazılan sahte 0'lar;
pano bu yüzden 0 kW gösteriyordu). Silme geri alınamaz; yalnızca bu üç türetilmiş anahtara dokunur.

Kullanım (WSL):  bash ../faz1/wsl-run.sh backfill_aggregates.py [--delete-stale]
"""
import argparse
import json
import os
import sys
import time
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, FAZ1)
sys.path.insert(0, HERE)
from tb_client import TB, load_env  # noqa: E402
import campus_common as cc  # noqa: E402

KEYS = {"energy": ("power_kw", "building_power_kw"), "water": ("flow_lpm", "building_flow_lpm")}


def series(tb, dev_id, key):
    now = int(time.time() * 1000)
    r = tb.req("GET", f"/api/plugins/telemetry/DEVICE/{dev_id}/values/timeseries?keys={key}&startTs=0&endTs={now}&limit=1000000&agg=NONE")
    return {int(p["ts"]): float(p["value"]) for p in r.get(key, [])}


def sum_by_ts(parts):
    """Her parçada bulunan zaman damgalarında toplam (eksik parça olan an atlanır)."""
    common = set.intersection(*(set(p) for p in parts)) if parts else set()
    return {t: round(sum(p[t] for p in parts), 3) for t in sorted(common)}


def post(tb, asset_id, key, values):
    rows = [{"ts": t, "values": {key: v}} for t, v in values.items()]
    for i in range(0, len(rows), 1000):
        tb.req("POST", f"/api/plugins/telemetry/ASSET/{asset_id}/timeseries/ANY", rows[i:i + 1000])


def delete_after(tb, asset_id, key, after_ts):
    now = int(time.time() * 1000) + 86_400_000
    tb.req("DELETE", f"/api/plugins/telemetry/ASSET/{asset_id}/timeseries/delete?keys={key}&deleteAllDataForKeys=false"
                     f"&startTs={after_ts + 1}&endTs={now}&rewriteLatestIfDeleted=true")


def main():
    ap = argparse.ArgumentParser(description="bina/kampüs toplamlarını sayaç verisinden yaz")
    ap.add_argument("--delete-stale", action="store_true", help="son sayaç verisinden sonraki toplam noktalarını sil")
    args = ap.parse_args()
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids_campus.json"), encoding="utf-8") as fh:
        ids = json.load(fh)
    meters = defaultdict(list)  # (bina, tür) -> [seri]
    for d in cc.devices():
        if d["kind"] in KEYS and d["name"] in ids["devices"]:
            meters[(d["building"], d["kind"])].append(series(tb, ids["devices"][d["name"]], KEYS[d["kind"]][0]))
    last_meter = max((max(s) for parts in meters.values() for s in parts if s), default=0)
    building_power = []
    for b in cc.BUILDINGS:
        aid = ids["building_ids"][b["name"]]
        for kind, (_, out_key) in KEYS.items():
            total = sum_by_ts(meters[(b["name"], kind)])
            post(tb, aid, out_key, total)
            if args.delete_stale:
                delete_after(tb, aid, out_key, last_meter)
            if kind == "energy":
                building_power.append(total)
            print(f"{b['name']}: {out_key} {len(total)} nokta")
    campus = sum_by_ts(building_power)
    post(tb, ids["campus_id"], "campus_power_kw", campus)
    if args.delete_stale:
        delete_after(tb, ids["campus_id"], "campus_power_kw", last_meter)
    print(f"Kampüs: campus_power_kw {len(campus)} nokta" + (f", son değer {campus[max(campus)]} kW" if campus else ""))


if __name__ == "__main__":
    assert sum_by_ts([{1: 1.0, 2: 2.0}, {2: 3.0, 3: 1.0}]) == {2: 5.0}  # yalnızca ortak an toplanır
    sys.exit(main())
