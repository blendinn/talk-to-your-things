"""Faz 3 -- Kampüs verisini (samples.csv) 12 cihaza HTTP telemetri ucundan gönderir.

Cihazlar iş parçacıklarına dağıtılır; her cihazın mesajları kendi iş parçacığında, zaman sırasıyla ve örnek başına bir
mesaj olarak gider (her mesaj tüm anahtarları taşır).

Kullanım (WSL):  bash ../faz1/wsl-run.sh publish_campus.py [--data data] [--start 0] [--limit 0] [--threads 4] [--rate 15]
  --rate: iş parçacığı başına hedef mesaj/sn
"""
import argparse
import csv
import http.client
import json
import os
import sys
import threading
import time
import urllib.parse
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, FAZ1)
from tb_client import load_env  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--limit", type=int, default=0, help="0 = hepsi")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--rate", type=float, default=15.0)
    args = ap.parse_args()

    env = load_env(os.path.join(FAZ1, "config.local.env"))
    url = urllib.parse.urlparse(env["TB_URL"])
    with open(os.path.join(HERE, "data", "device_tokens.local.json"), encoding="utf-8") as fh:
        tokens = json.load(fh)

    ts_by_idx = {}
    values = defaultdict(lambda: defaultdict(dict))   # device -> idx -> {key: value}
    with open(os.path.join(HERE, args.data, "samples.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            idx = int(r["idx"])
            ts_by_idx[idx] = int(r["ts_ms"])
            values[r["device"]][idx][r["key"]] = int(r["value"]) if r["key"] == "occupancy" else float(r["value"])
    n = max(ts_by_idx) + 1
    end = n if not args.limit else min(n, args.start + args.limit)
    devices = sorted(values)
    groups = [devices[i::args.threads] for i in range(args.threads)]
    sent, errors, lock = [0], [0], threading.Lock()

    def worker(devs):
        conn = http.client.HTTPConnection(url.hostname, url.port or 80, timeout=30)
        t0, k = time.time(), 0
        for idx in range(args.start, end):
            for dev in devs:
                body = json.dumps({"ts": ts_by_idx[idx], "values": values[dev][idx]})
                for attempt in range(8):
                    try:
                        conn.request("POST", f"/api/v1/{tokens[dev]}/telemetry", body, {"Content-Type": "application/json"})
                        resp = conn.getresponse()
                        resp.read()
                        if resp.status == 200:
                            break
                        if resp.status == 429:
                            time.sleep(0.5 * (attempt + 1))
                            continue
                        raise RuntimeError(f"HTTP {resp.status}")
                    except (ConnectionError, http.client.HTTPException, OSError, RuntimeError):
                        conn.close()
                        conn = http.client.HTTPConnection(url.hostname, url.port or 80, timeout=30)
                        time.sleep(0.5)
                else:
                    with lock:
                        errors[0] += 1
                k += 1
                with lock:
                    sent[0] += 1
                delay = t0 + k / args.rate - time.time()
                if delay > 0:
                    time.sleep(delay)

    t_start = time.time()
    threads = [threading.Thread(target=worker, args=(g,)) for g in groups]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    el = time.time() - t_start
    print(f"tamam: {sent[0]} mesaj ({len(devices)} cihaz, idx {args.start}..{end - 1}), {el:.1f} sn, {sent[0] / el:.0f} msg/sn, hata: {errors[0]}", flush=True)


if __name__ == "__main__":
    main()
