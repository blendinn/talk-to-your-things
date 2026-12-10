"""Faz 3 -- Backfill verisi için aggregation CF'lerini düzeltir.

Sorun: Zamanlanmış güncelleme (scheduledUpdateEnabled) başlangıç durumundaki varsayılan değerlerle her 10 sn'de "şimdi" zaman
damgalı 0.0 yazıyor; geçmişe dönük yüklenen veri durumu güncelleyemediği için en son değer sıfır görünüyor.
Çözüm: zamanlanmış güncellemeyi kapat, veri sonrası sıfır noktalarını sil, geçmişi yeniden işle (reprocessing).
(Gerçek zamanlı akışta zamanlanmış güncelleme açık bırakılabilir.)

Kullanım (WSL):  bash ../faz1/wsl-run.sh fix_agg.py
"""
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
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids_campus.json"), encoding="utf-8") as fh:
        ids = json.load(fh)
    with open(os.path.join(HERE, "data", "samples.csv"), encoding="utf-8") as fh:
        ts = [int(r["ts_ms"]) for r in csv.DictReader(fh)]
    t0, t1 = min(ts), max(ts)

    cf_ids = ids["cf_ids"]["building"] + ids["cf_ids"]["campus"]
    for cf_id in cf_ids:
        cf = tb.req("GET", f"/api/calculatedField/{cf_id}")
        cf["configuration"]["scheduledUpdateEnabled"] = False
        tb.req("POST", "/api/calculatedField", cf)
    print("zamanlanmış güncelleme kapatıldı:", len(cf_ids), "CF")
    time.sleep(3)

    now = int(time.time() * 1000)
    targets = [("ASSET", bid, ["building_power_kw", "building_flow_lpm"]) for bid in ids["building_ids"].values()]
    targets.append(("ASSET", ids["campus_id"], ["campus_power_kw"]))
    def delete_after_data():
        for etype, eid, keys in targets:
            tb.req("DELETE", f"/api/plugins/telemetry/{etype}/{eid}/timeseries/delete?keys={','.join(keys)}"
                             f"&startTs={t1 + 1}&endTs={now + 86400000}&deleteAllDataForKeys=false&rewriteLatestIfDeleted=true")

    delete_after_data()
    print("veri sonrası (zamanlanmış) sıfır noktaları silindi")
    for cf_id in cf_ids:
        tb.req("GET", f"/api/calculatedField/{cf_id}/reprocessAndWait?startTs={t0}&endTs={t1 + 1}", timeout=900)
    print("yeniden işleme tamamlandı")
    time.sleep(5)
    now = int(time.time() * 1000)
    delete_after_data()   # yeniden işleme sırasında üst seviye CF'nin "şimdi" zamanlı yazdığı noktaları da temizle
    print("yeniden işleme sonrası veri dışı noktalar silindi")

    for etype, eid, keys in targets:
        latest = tb.req("GET", f"/api/plugins/telemetry/{etype}/{eid}/values/timeseries?keys={','.join(keys)}"
                               f"&startTs=0&endTs={now + 86400000 * 2}&limit=1&agg=NONE")
        print(eid[:8], {k: (v[0]["ts"], v[0]["value"]) for k, v in latest.items()}, "| veri sonu ts:", t1)


if __name__ == "__main__":
    main()
