"""Faz 3 -- Aggregation CF'sinin canlı akışta (şimdiki zaman damgası) bina toplamını doğru yazdığını sınar.

Geçici "Agg Test Blok" (Building profili) ve iki enerji sayacı kurulur, sayaçlar power_kw gönderir,
building_power_kw son değeri beklenen toplamla karşılaştırılır. Sonunda geçici varlıklar silinir.

Kullanım (WSL):  bash ../faz1/wsl-run.sh agg_realtime_e2e.py
"""
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, FAZ1)
from ttyt_client import TB, load_env  # noqa: E402

ASSET, METERS = "Agg Test Blok", ("agg-test-energy-1", "agg-test-energy-2")


def post(base, token, value):
    req = urllib.request.Request(f"{base}/api/v1/{token}/telemetry", data=json.dumps({"power_kw": value}).encode(),
                                 method="POST", headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=10).read()


def latest(tb, asset_id):
    r = tb.req("GET", f"/api/plugins/telemetry/ASSET/{asset_id}/values/timeseries?keys=building_power_kw")
    pts = r.get("building_power_kw") or [{"value": None}]
    return None if pts[0]["value"] is None else float(pts[0]["value"])


def wait_value(tb, asset_id, want, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        if latest(tb, asset_id) == want:
            return True
        time.sleep(1)
    return False


def main():
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    base = env["TB_URL"].rstrip("/")
    tb = TB(base, env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids_campus.json"), encoding="utf-8") as fh:
        ids = json.load(fh)
    asset = tb.req("POST", "/api/asset", {"name": ASSET, "type": "Building", "label": ASSET,
                                          "assetProfileId": {"entityType": "ASSET_PROFILE", "id": ids["asset_profiles"]["Building"]}})
    aid, dev_ids, ok = asset["id"]["id"], [], True
    try:
        tokens = []
        for name in METERS:
            d = tb.req("POST", "/api/device", {"name": name, "deviceProfileId": {"entityType": "DEVICE_PROFILE",
                                                                                 "id": ids["device_profiles"]["campus-energy-meter"]}})
            dev_ids.append(d["id"]["id"])
            tokens.append(tb.device_token(d["id"]["id"]))
            tb.req("POST", "/api/relation", {"from": {"entityType": "ASSET", "id": aid}, "to": {"entityType": "DEVICE", "id": d["id"]["id"]},
                                             "type": "Contains", "typeGroup": "COMMON"})
        time.sleep(5)  # CF'nin yeni ilişkileri görmesi için
        for step, (v1, v2, want) in enumerate([(10.0, 15.0, 25.0), (20.0, None, 35.0)], 1):
            t0 = time.time()
            post(base, tokens[0], v1)
            if v2 is not None:
                post(base, tokens[1], v2)
            passed = wait_value(tb, aid, want)
            ok &= passed
            print(("GEÇTİ " if passed else "KALDI ") + f"adım {step}: building_power_kw={latest(tb, aid)} beklenen {want} "
                  f"({time.time() - t0:.1f} sn)", flush=True)
    finally:
        for d in dev_ids:
            tb.req("DELETE", f"/api/device/{d}")
        tb.req("DELETE", f"/api/asset/{aid}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
