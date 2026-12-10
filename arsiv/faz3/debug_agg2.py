"""Faz 3 -- Aggregation CF'si için hata ayıklama günlüğünü açar (--enable) ya da son olayları gösterir (--show).

Kullanım (WSL):  bash ../faz1/wsl-run.sh debug_agg2.py --enable    ve sonra   --show
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, FAZ1)
from ttyt_client import TB, load_env  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--enable", action="store_true")
    ap.add_argument("--show", action="store_true")
    args = ap.parse_args()
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids_campus.json"), encoding="utf-8") as fh:
        ids = json.load(fh)
    cf_id = ids["cf_ids"]["building"][0]   # Building power (sum of meters)
    if args.enable:
        cf = tb.req("GET", f"/api/calculatedField/{cf_id}")
        cf["debugSettings"] = {"failuresEnabled": True, "allEnabled": True, "allEnabledUntil": int(time.time() * 1000) + 900000}
        tb.req("POST", "/api/calculatedField", cf)
        print("debug açıldı (15 dk)")
    if args.show:
        try:
            ev = tb.req("GET", f"/api/calculatedField/{cf_id}/debug")
            print(json.dumps(ev, indent=1)[:3500] if ev else "(olay yok)")
        except RuntimeError as err:
            print("debug alınamadı:", str(err)[:300])


if __name__ == "__main__":
    main()
