"""Faz 1 -- Cihazdaki ham 'temperature' kayıt sayısı dataset.csv'deki örnek sayısına ulaşana kadar bekler.

Kullanım (WSL):  bash wsl-run.sh wait_ingest.py [--timeout 540]
"""
import argparse
import csv
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ttyt_client import TB, load_env  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def count_points(tb, dev, key, t0, t1):
    total, cursor = 0, t0
    while cursor <= t1:
        end = min(cursor + 86400000, t1 + 1)  # endTs dışlayıcı (exclusive)
        chunk = tb.req("GET", f"/api/plugins/telemetry/DEVICE/{dev}/values/timeseries?keys={key}"
                              f"&startTs={cursor}&endTs={end}&limit=100000&agg=NONE")
        total += len(chunk.get(key, []))
        cursor = end
    return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeout", type=int, default=540)
    args = ap.parse_args()
    env = load_env(os.path.join(HERE, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids.json"), encoding="utf-8") as fh:
        dev = json.load(fh)["device_id"]
    with open(os.path.join(HERE, "data", "dataset.csv"), encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    n, t0, t1 = len(rows), int(rows[0]["ts_ms"]), int(rows[-1]["ts_ms"])
    deadline = time.time() + args.timeout
    last = -1
    while time.time() < deadline:
        got = count_points(tb, dev, "temperature", t0, t1)
        if got != last:
            print(f"  temperature kayıtları: {got}/{n}", flush=True)
            last = got
        if got >= n:
            print("tamam: tüm ham veri cihazda.")
            return
        time.sleep(15)
    print("zaman aşımı; son sayı:", last)
    sys.exit(1)


if __name__ == "__main__":
    main()
