"""Faz 2 -- Bir cihazdaki telemetri anahtarlarının kayıt sayısını ve son değerlerini gösterir (smoke test).

Kullanım (WSL):  bash ../faz1/wsl-run.sh count_keys.py <cihaz-adı> <veri-klasörü: data|data_b>
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, FAZ1)
from ttyt_client import TB, load_env  # noqa: E402

KEYS = ["temperature", "k1_zscore", "k1_anomaly", "k1_rule", "k1_baseline", "k1_sigma"]


def main():
    name, data_dir = sys.argv[1], sys.argv[2]
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids_k1.json"), encoding="utf-8") as fh:
        dev = json.load(fh)["devices"][name]["id"]
    with open(os.path.join(FAZ1, data_dir, "dataset.csv"), encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    t0, t1 = int(rows[0]["ts_ms"]), int(rows[-1]["ts_ms"])
    counts = {}
    for key in KEYS:
        total, cursor = 0, t0
        while cursor <= t1:
            end = min(cursor + 86400000, t1 + 1)
            chunk = tb.req("GET", f"/api/plugins/telemetry/DEVICE/{dev}/values/timeseries?keys={key}"
                                  f"&startTs={cursor}&endTs={end}&limit=100000&agg=NONE")
            total += len(chunk.get(key, []))
            cursor = end
        counts[key] = total
    print(f"{name}: kayıt sayıları (veri seti {data_dir}, {len(rows)} örnek):", counts)
    last = tb.req("GET", f"/api/plugins/telemetry/DEVICE/{dev}/values/timeseries?keys={','.join(KEYS)}"
                         f"&limit=2&agg=NONE&orderBy=DESC&useStrictDataTypes=true")
    for key in KEYS:
        print(f"  {key:12} son: {[p['value'] for p in last.get(key, [])]}")


if __name__ == "__main__":
    main()
