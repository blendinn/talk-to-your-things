"""Faz 3 -- Kampüs cihazlarında/varlıklarında anahtar kayıt sayıları, alarmlar ve toplam CF çıktıları (smoke test / tamlık).

Kullanım (WSL):  bash ../faz1/wsl-run.sh count_campus.py [--data data]
"""
import argparse
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, FAZ1)
sys.path.insert(0, HERE)
from ttyt_client import TB, load_env  # noqa: E402
import campus_common as cc  # noqa: E402


def count(tb, etype, eid, key, t0, t1):
    total, cursor = 0, t0
    while cursor <= t1:
        end = min(cursor + 86400000, t1 + 1)
        chunk = tb.req("GET", f"/api/plugins/telemetry/{etype}/{eid}/values/timeseries?keys={key}"
                              f"&startTs={cursor}&endTs={end}&limit=100000&agg=NONE")
        total += len(chunk.get(key, []))
        cursor = end
    return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    args = ap.parse_args()
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids_campus.json"), encoding="utf-8") as fh:
        ids = json.load(fh)
    with open(os.path.join(HERE, args.data, "samples.csv"), encoding="utf-8") as fh:
        ts = [int(r["ts_ms"]) for r in csv.DictReader(fh)]
    t0, t1 = min(ts), max(ts)
    print("cihaz telemetri kayıt sayıları (ham | k1 zscore | k1 anomaly):")
    for d in cc.devices():
        dev = ids["devices"][d["name"]]
        row = []
        for key in cc.DEVICE_PROFILES[d["profile"]][1][:1]:
            row.append(count(tb, "DEVICE", dev, key, t0, t1))
        mon = [k for k in cc.MONITORED if cc.MONITORED[k]["kind"] == d["kind"]]
        if mon:
            pre = cc.MONITORED[mon[0]]["prefix"]
            row.append(count(tb, "DEVICE", dev, pre + "zscore", t0, t1))
            row.append(count(tb, "DEVICE", dev, pre + "anomaly", t0, t1))
        print(f"  {d['name']:<22} {row}")
    print("bina/kampüs toplam CF çıktıları:")
    for name, bid in ids["building_ids"].items():
        print(f"  {name:<8} building_power_kw={count(tb, 'ASSET', bid, 'building_power_kw', t0, t1)} building_flow_lpm={count(tb, 'ASSET', bid, 'building_flow_lpm', t0, t1)}")
    print(f"  Kampüs   campus_power_kw={count(tb, 'ASSET', ids['campus_id'], 'campus_power_kw', t0, t1)}")
    total, by_type = 0, {}
    for d in cc.devices():
        al = tb.req("GET", f"/api/alarm/DEVICE/{ids['devices'][d['name']]}?pageSize=1000&page=0&sortProperty=createdTime&sortOrder=ASC")
        for a in al.get("data", []):
            total += 1
            by_type[a["type"]] = by_type.get(a["type"], 0) + 1
    print("alarmlar (cihaz düzeyinde):", total, by_type)


if __name__ == "__main__":
    main()
