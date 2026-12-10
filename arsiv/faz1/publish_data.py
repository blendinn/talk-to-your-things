"""Faz 1 -- data/dataset.csv'yi cihazın HTTP telemetri ucuna, örnek başına bir mesaj olarak sırayla gönderir.

Her örnek kendi zaman damgasıyla (geçmişe dönük) gönderilir; calculated field penceresi son kaydın
zamanına göre çalıştığı için geçmiş veri hızlı yüklenebilir.

Kullanım (WSL):  bash wsl-run.sh publish_data.py [--limit N] [--start K] [--rate MSG_PER_SEC]
"""
import argparse
import csv
import http.client
import json
import os
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ttyt_client import load_env  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="yalnızca ilk N örnek (0 = hepsi)")
    ap.add_argument("--start", type=int, default=0, help="bu örnek indeksinden başla")
    ap.add_argument("--rate", type=float, default=100.0, help="hedef mesaj/sn")
    ap.add_argument("--dir", default="data", help="veri klasörü (faz1/ altında): data, data_b, data_c")
    ap.add_argument("--token-file", default="device_token.local", help="cihaz erişim anahtarı dosyası (veri klasöründe)")
    args = ap.parse_args()

    data_dir = os.path.join(HERE, args.dir)
    env = load_env(os.path.join(HERE, "config.local.env"))
    url = urllib.parse.urlparse(env["TB_URL"])
    with open(os.path.join(data_dir, args.token_file), encoding="utf-8") as fh:
        token = fh.read().strip()
    with open(os.path.join(data_dir, "dataset.csv"), encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    rows = rows[args.start:(args.start + args.limit) if args.limit else None]

    def connect():
        return http.client.HTTPConnection(url.hostname, url.port or 80, timeout=30)

    conn = connect()
    path = f"/api/v1/{token}/telemetry"
    t0 = time.time()
    for k, row in enumerate(rows):
        body = json.dumps({"ts": int(row["ts_ms"]), "values": {"temperature": float(row["temperature"])}})
        for attempt in range(8):
            try:
                conn.request("POST", path, body, {"Content-Type": "application/json"})
                resp = conn.getresponse()
                resp.read()
                if resp.status == 200:
                    break
                if resp.status == 429:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                raise RuntimeError(f"HTTP {resp.status} (örnek {row['seq']})")
            except (ConnectionError, http.client.HTTPException, OSError):
                conn.close()
                conn = connect()
                time.sleep(0.5)
        else:
            raise RuntimeError(f"örnek {row['seq']} gönderilemedi")
        delay = t0 + (k + 1) / args.rate - time.time()
        if delay > 0:
            time.sleep(delay)
        if (k + 1) % 500 == 0:
            print(f"  {k + 1}/{len(rows)} gönderildi ({(k + 1) / (time.time() - t0):.0f} msg/sn)")
    elapsed = time.time() - t0
    print(f"tamam: {len(rows)} örnek, {elapsed:.1f} sn, ortalama {len(rows) / elapsed:.0f} msg/sn")


if __name__ == "__main__":
    main()
