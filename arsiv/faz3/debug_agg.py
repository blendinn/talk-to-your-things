"""Faz 3 -- Aggregation CF'leri neden çıktı üretmiyor? Varlık anahtarlarını ve CF hata olaylarını gösterir."""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, FAZ1)
from ttyt_client import TB, load_env  # noqa: E402


def main():
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids_campus.json"), encoding="utf-8") as fh:
        ids = json.load(fh)
    now = int(time.time() * 1000)
    bid = ids["building_ids"]["A Blok"]
    print("A Blok zaman serisi anahtarları:", tb.req("GET", f"/api/plugins/telemetry/ASSET/{bid}/keys/timeseries"))
    latest = tb.req("GET", f"/api/plugins/telemetry/ASSET/{bid}/values/timeseries?keys=building_power_kw,building_flow_lpm"
                           f"&startTs=0&endTs={now + 86400000 * 365}&limit=3&agg=NONE")
    print("A Blok son değerler (tüm zamanlar):", latest)
    rel = tb.req("GET", f"/api/relations?fromId={bid}&fromType=ASSET")
    print("A Blok ilişkileri:", [(r["type"], r["to"]["entityType"]) for r in rel][:10], "toplam", len(rel))
    for grp in ("building", "campus"):
        for cf_id in ids["cf_ids"][grp]:
            cf = tb.req("GET", f"/api/calculatedField/{cf_id}")
            try:
                dbg = tb.req("GET", f"/api/calculatedField/{cf_id}/debug")
                text = json.dumps(dbg)[:500] if dbg else "(debug olayı yok)"
            except RuntimeError as err:
                text = f"(debug alınamadı: {str(err)[:150]})"
            print(f"{grp}: {cf['name']} -> {text}")


if __name__ == "__main__":
    main()
