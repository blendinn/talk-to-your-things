"""Faz 1 -- Saklanmış ham telemetri üzerinde skor CF'sini yeniden işletir (CF reprocessing).

Neden: Canlı akışta CF, aynı cihazdan hızlı gelen mesajları birleştirip bazılarının çıktısını atlıyor
(bkz. NOTLAR.md, Faz 1). Reprocessing, geçmiş veriyi sırayla yeniden işleyerek her örnek için çıktı üretir.

Kullanım (WSL):  bash wsl-run.sh reprocess.py [--upto N]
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--upto", type=int, default=0, help="yalnızca ilk N örneği işle (0 = hepsi)")
    args = ap.parse_args()

    env = load_env(os.path.join(HERE, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids.json"), encoding="utf-8") as fh:
        ids = json.load(fh)
    with open(os.path.join(HERE, "data", "dataset.csv"), encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if args.upto:
        rows = rows[:args.upto]
    start_ts, end_ts = int(rows[0]["ts_ms"]), int(rows[-1]["ts_ms"])
    cf = ids["cf_score_id"]

    print("doğrulama:", json.dumps(tb.req("GET", f"/api/calculatedField/{cf}/reprocess/validate"))[:400])
    t0 = time.time()
    tb.req("GET", f"/api/calculatedField/{cf}/reprocessAndWait?startTs={start_ts}&endTs={end_ts}", timeout=900)
    print(f"reprocessAndWait tamamlandı: {time.time() - t0:.1f} sn, {len(rows)} örnek aralığı")
    try:
        print("son iş:", json.dumps(tb.req("GET", f"/api/calculatedField/{cf}/reprocess/job"))[:500])
    except RuntimeError as err:
        print("iş bilgisi alınamadı:", str(err)[:200])


if __name__ == "__main__":
    main()
