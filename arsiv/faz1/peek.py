"""Faz 1 -- Cihazın son telemetri değerlerini, CF durumunu ve alarmları gösterir (hata ayıklama / smoke test).

Kullanım (WSL):  bash wsl-run.sh peek.py [--n 8]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ttyt_client import TB, load_env  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=8)
    args = ap.parse_args()

    env = load_env(os.path.join(HERE, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids.json"), encoding="utf-8") as fh:
        ids = json.load(fh)
    dev = ids["device_id"]

    keys = "temperature,zscore,wstd,flat,anomaly"
    data = tb.req("GET", f"/api/plugins/telemetry/DEVICE/{dev}/values/timeseries"
                         f"?keys={keys}&limit={args.n}&agg=NONE&orderBy=DESC&useStrictDataTypes=true")
    for key in keys.split(","):
        pts = data.get(key, [])
        print(f"{key:12} n={len(pts):>2}  son değerler (yeniden eskiye): {[p['value'] for p in pts]}")

    # her anahtar için toplam kayıt sayısı (son 4 gün)
    import time
    end = int(time.time() * 1000)
    start = end - 4 * 86400 * 1000
    counts = {}
    for key in ("temperature", "zscore", "anomaly"):
        total = 0
        cursor = start
        while cursor < end:
            chunk = tb.req("GET", f"/api/plugins/telemetry/DEVICE/{dev}/values/timeseries?keys={key}"
                                  f"&startTs={cursor}&endTs={min(cursor + 86400000, end)}&limit=100000&agg=NONE")
            total += len(chunk.get(key, []))
            cursor += 86400000
        counts[key] = total
    print("kayıt sayıları:", counts)

    for cf_key in ("cf_score_id", "cf_alarm_id"):
        try:
            dbg = tb.req("GET", f"/api/calculatedField/{ids[cf_key]}/debug")
            text = json.dumps(dbg)[:700] if dbg else "(debug olayı yok)"
        except RuntimeError as err:
            text = f"(debug alınamadı: {str(err)[:160]})"
        print(f"{cf_key} son debug olayı:", text)

    alarms = tb.req("GET", f"/api/alarm/DEVICE/{dev}?pageSize=100&page=0&sortProperty=createdTime&sortOrder=ASC")
    print(f"alarm sayısı: {alarms.get('totalElements')}")
    for a in alarms.get("data", [])[:5]:
        print("  ", {k: a.get(k) for k in ("type", "severity", "status", "startTs", "endTs", "clearTs", "createdTime")})


if __name__ == "__main__":
    main()
