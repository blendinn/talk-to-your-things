"""Faz 4 -- Platform alarm kurallarını yapay değerlerle sınar: eşik üstü değer -> alarm doğmalı, normal değer -> alarm temizlenmeli.
(Gerçek yük bu eşiklere ulaşmadı: heap en çok ~%40, kural motoru ort. süresi 1 sn altında kaldı.)

Kullanım (WSL):  bash ../faz1/wsl-run.sh test_alarms.py [--hold]   (--hold: alarmı temizlemeden bırak; ekran görüntüsü için)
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


def post(base, token, values):
    body = json.dumps({"ts": int(time.time() * 1000), "values": values}).encode()
    req = urllib.request.Request(f"{base}/api/v1/{token}/telemetry", data=body, method="POST",
                                 headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=10).read()


def alarms(tb, device_id):
    reply = tb.req("GET", f"/api/alarm/DEVICE/{device_id}?searchStatus=ANY&pageSize=20&page=0")
    return [(a["type"], a["severity"], a["status"]) for a in reply["data"]]


def main():
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    base = env["TB_URL"].rstrip("/")
    tb = TB(base, env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids_monitor.json"), encoding="utf-8") as fh:
        device_id = json.load(fh)["device_id"]
    with open(os.path.join(HERE, "data", "monitor_token.local"), encoding="utf-8") as fh:
        token = fh.read().strip()

    print("başlangıç alarmları:", alarms(tb, device_id))
    post(base, token, {"heap_used_pct": 92.0, "re_mean_ms": 1500.0})
    time.sleep(6)
    print("eşik üstü değerden sonra:", alarms(tb, device_id))
    if "--hold" in sys.argv:
        print("alarmlar açık bırakıldı")
        return
    post(base, token, {"heap_used_pct": 40.0, "re_mean_ms": 80.0})
    time.sleep(6)
    print("normal değerden sonra:", alarms(tb, device_id))


if __name__ == "__main__":
    main()
