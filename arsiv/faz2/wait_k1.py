"""Faz 2 -- Her iki K1 cihazında k1_zscore kayıt sayısı örnek sayısına ulaşana kadar bekler.

Kullanım (WSL):  bash ../faz1/wsl-run.sh wait_k1.py [--timeout 480]
"""
import argparse
import csv
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, FAZ1)
from ttyt_client import TB, load_env  # noqa: E402

TARGETS = [("anomaly-sensor-k1-a", "data"), ("anomaly-sensor-k1-b", "data_b")]


def count(tb, dev, key, t0, t1):
    total, cursor = 0, t0
    while cursor <= t1:
        end = min(cursor + 86400000, t1 + 1)
        chunk = tb.req("GET", f"/api/plugins/telemetry/DEVICE/{dev}/values/timeseries?keys={key}"
                              f"&startTs={cursor}&endTs={end}&limit=100000&agg=NONE")
        total += len(chunk.get(key, []))
        cursor = end
    return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeout", type=int, default=480)
    args = ap.parse_args()
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids_k1.json"), encoding="utf-8") as fh:
        ids = json.load(fh)["devices"]
    info = {}
    for name, data_dir in TARGETS:
        with open(os.path.join(FAZ1, data_dir, "dataset.csv"), encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        info[name] = (ids[name]["id"], len(rows), int(rows[0]["ts_ms"]), int(rows[-1]["ts_ms"]))
    deadline = time.time() + args.timeout
    last = None
    while time.time() < deadline:
        cur = {name: (count(tb, i[0], "temperature", i[2], i[3]), count(tb, i[0], "k1_zscore", i[2], i[3]))
               for name, i in info.items()}
        if cur != last:
            print("  " + "; ".join(f"{n}: ham={a}/{info[n][1]} k1={b}/{info[n][1]}" for n, (a, b) in cur.items()), flush=True)
            last = cur
        if all(cur[n][1] >= info[n][1] for n in info):
            print("tamam: iki cihazda da tüm çıktılar var.")
            return
        time.sleep(15)
    print("zaman aşımı")
    sys.exit(1)


if __name__ == "__main__":
    main()
