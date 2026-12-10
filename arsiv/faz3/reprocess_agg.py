"""Faz 3 -- Geriye dönük yüklenen veride bina/kampüs toplam CF'lerini yeniden işler (reprocessing).

Neden: Aggregation CF'sinin bağımsız değişken durumu başlangıçta "şimdi" zaman damgalı varsayılan değerle açılıyor;
geçmiş zaman damgalı (backfill) telemetri bu durumu güncelleyemiyor. Yeniden işleme geçmiş veriyi sırayla işler.
Sıra: önce bina CF'leri, sonra kampüs CF'si (alttan üste).

Kullanım (WSL):  bash ../faz1/wsl-run.sh reprocess_agg.py [--data data]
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
    for group in ("building", "campus"):
        for cf_id in ids["cf_ids"][group]:
            name = tb.req("GET", f"/api/calculatedField/{cf_id}")["name"]
            try:
                val = tb.req("GET", f"/api/calculatedField/{cf_id}/reprocess/validate")
                t = time.time()
                tb.req("GET", f"/api/calculatedField/{cf_id}/reprocessAndWait?startTs={t0}&endTs={t1 + 1}", timeout=900)
                print(f"{group}: {name}: doğrulama={json.dumps(val)[:120]}  tamamlandı ({time.time() - t:.1f} sn)")
            except RuntimeError as err:
                print(f"{group}: {name}: HATA {str(err)[:300]}")


if __name__ == "__main__":
    main()
