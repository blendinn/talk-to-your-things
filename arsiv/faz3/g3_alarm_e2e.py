"""G3 uçtan uca sınama: kampüs zincirinde K1 alarmı -> yerel AI açıklaması -> alarm yorumu + (sahte) Telegram.

Geçici bir cihaz (campus-g3-test-env, campus-env-sensor profili, binaya bağlı değil) K1 çıktısı biçiminde telemetri
gönderir; ALARM CF "Temperature anomaly (K1)" alarmını açar, zincir "Alarm Created" dalından ttyt-api'yi çağırır.
Sınanan: sahte Telegram'a açıklamalı mesaj gider; ttyt-api'de servis hesabı varsa alarmda "AI açıklaması" yorumu
oluşur. Sonunda alarm temizlenir, cihaz silinir ve zincir Telegram'sız hâline döner.

Kullanım (WSL):  bash ../faz1/wsl-run.sh g3_alarm_e2e.py [--no-comment]   # servis hesabı yoksa --no-comment
"""
import argparse
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, FAZ1)
sys.path.insert(0, HERE)
from ttyt_client import TB, load_env  # noqa: E402
import setup_campus as sc  # noqa: E402
from mock_telegram import MockTelegram  # noqa: E402
import telegram_e2e as t  # noqa: E402

DEVICE = "campus-g3-test-env"
ALARM_TYPE = "Temperature anomaly (K1)"


def post(base, token, payload):
    req = urllib.request.Request(f"{base}/api/v1/{token}/telemetry", data=json.dumps(payload).encode(),
                                 method="POST", headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=10).read()


def main():
    ap = argparse.ArgumentParser(description="G3 kampüs alarm açıklaması sınaması")
    ap.add_argument("--no-comment", action="store_true", help="alarm yorumunu bekleme (ttyt-api'de servis hesabı yok)")
    args = ap.parse_args()
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    base = env["TB_URL"].rstrip("/")
    tb = TB(base, env["TB_USERNAME"], env["TB_PASSWORD"])
    profile = tb.find_device_profile("campus-env-sensor")
    if profile is None:
        raise SystemExit("kampüs kurulu değil (setup_campus.py)")
    device = tb.find_device(DEVICE) or tb.req("POST", "/api/device", {
        "name": DEVICE, "label": "G3 sınama", "deviceProfileId": {"entityType": "DEVICE_PROFILE", "id": profile["id"]["id"]}})
    dev_id = device["id"]["id"]
    token = tb.device_token(dev_id)
    mock = MockTelegram(t.PORT).start()
    ok = True
    try:
        sc.apply_chain(tb, "ALERT", api_base=t.MOCK_URL, token=t.TOKEN)
        time.sleep(3)
        post(base, token, {"k1_temp_anomaly": 0, "k1_temp_zscore": 0.3})
        time.sleep(2)
        t0 = time.time()
        post(base, token, {"k1_temp_anomaly": 1, "k1_temp_zscore": 7.5, "k1_temp_rule": 1,
                           "k1_temp_baseline": 22.1, "k1_temp_sigma": 0.4})
        t.wait_for(lambda: mock.messages("ALERT"), timeout=150)
        msgs = mock.messages("ALERT")
        text = msgs[0]["body"]["text"] if msgs else ""
        passed = DEVICE in text and "AI açıklaması: " in text and "$[" not in text
        ok &= passed
        print(("GEÇTİ " if passed else "KALDI ") + f"Telegram ({time.time() - t0:.1f} sn) -> {text!r}", flush=True)
        alarms = tb.req("GET", f"/api/v2/alarm/DEVICE/{dev_id}?pageSize=5&page=0&sortProperty=createdTime&sortOrder=DESC")["data"]
        alarm = next((a for a in alarms if a["type"] == ALARM_TYPE), None)
        if alarm is None:
            print("KALDI alarm bulunamadı")
            return 1
        if not args.no_comment:
            comments = tb.req("GET", f"/api/alarm/{alarm['id']['id']}/comment?pageSize=10&page=0")["data"]
            ai = [c["comment"].get("text", "") for c in comments if c["comment"].get("text", "").startswith("AI açıklaması")]
            ok &= bool(ai)
            print(("GEÇTİ " if ai else "KALDI ") + f"alarm yorumu -> {ai[:1]!r}", flush=True)
        tb.req("POST", f"/api/alarm/{alarm['id']['id']}/clear")
    finally:
        mock.stop()
        sc.apply_chain(tb)
        tb.req("DELETE", f"/api/device/{dev_id}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
