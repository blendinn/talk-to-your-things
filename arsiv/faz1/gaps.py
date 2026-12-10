"""Faz 1 -- Hangi örnekler için CF çıktısı (zscore) üretilmedi? Boşlukları indeks aralığı olarak yazar.

Kullanım (WSL):  bash wsl-run.sh gaps.py [--upto N]
"""
import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ttyt_client import TB, load_env  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def ranges(idx):
    out, start, prev = [], None, None
    for i in idx:
        if start is None:
            start = prev = i
        elif i == prev + 1:
            prev = i
        else:
            out.append((start, prev))
            start = prev = i
    if start is not None:
        out.append((start, prev))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--upto", type=int, default=0, help="yalnızca ilk N örneği incele (0 = hepsi)")
    ap.add_argument("--key", default="zscore", help="hangi telemetri anahtarı (temperature, zscore, ...)")
    args = ap.parse_args()

    env = load_env(os.path.join(HERE, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids.json"), encoding="utf-8") as fh:
        dev = json.load(fh)["device_id"]
    with open(os.path.join(HERE, "data", "dataset.csv"), encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if args.upto:
        rows = rows[:args.upto]

    t0, t1 = int(rows[0]["ts_ms"]), int(rows[-1]["ts_ms"])
    got = set()
    cursor = t0
    while cursor <= t1:
        chunk = tb.req("GET", f"/api/plugins/telemetry/DEVICE/{dev}/values/timeseries?keys={args.key}"
                              f"&startTs={cursor}&endTs={min(cursor + 86400000, t1 + 1)}&limit=100000&agg=NONE")
        got.update(p["ts"] for p in chunk.get(args.key, []))
        cursor += 86400000
    have_t = {int(r["ts_ms"]): int(r["seq"]) for r in rows}
    produced = sorted(have_t[t] for t in got if t in have_t)
    missing = [int(r["seq"]) for r in rows if int(r["ts_ms"]) not in got]
    print(f"incelenen örnek: {len(rows)}, CF çıktısı olan: {len(produced)}, olmayan: {len(missing)}")
    print("eksik indeks aralıkları:", ranges(missing)[:40])


if __name__ == "__main__":
    main()
