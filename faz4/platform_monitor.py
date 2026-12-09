"""Faz 4 -- Platform izleyici: ThingsBoard'un kendi Prometheus metriklerini ThingsBoard'a telemetri olarak geri yazar.

Neden? "Platformu izleyen platform": ThingsBoard kendi sağlığını kendi panosunda gösterir ve kendi alarm kurallarıyla
uyarır (Grafana/Prometheus sunucusu kurmadan). Yine de /actuator/prometheus standart biçimde açıktır, istenirse
gerçek Prometheus da aynı uçtan çeker (bkz. observability/prometheus.yml).

Her aralıkta (varsayılan 5 sn) şu anahtarları "tb-platform-monitor" cihazına yazar:
  cpu_cores_used     ThingsBoard JVM'in kullandığı çekirdek sayısı (process_cpu_usage x mantıksal işlemci)
  other_cores        makinenin kullandığı çekirdek - JVM (çoğunlukla PostgreSQL ve yük üreteci) [aynı makinede çalışırsa, /proc]
  heap_used_mb / heap_used_pct   JVM heap kullanımı ve Xmx'e oranı
  gc_pause_ms_per_s  GC duraklamasının saniyeye düşen ms'si
  threads_live       canlı iş parçacığı
  db_pool_active / db_pool_pending   Hikari bağlantı havuzu (etkin / bekleyen)
  re_msgs_per_s      kural motoru 'Main' kuyruğunda işlenen ileti/sn (başarılı)
  re_failed_per_s    başarısız + zaman aşımı ileti/sn
  re_mean_ms         kural motorunda ileti başına ortalama işleme süresi (ms)

Kullanım (WSL):  bash ../faz1/wsl-run.sh platform_monitor.py [--interval 5] [--duration 600] [--once]
"""
import argparse
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, HERE)
sys.path.insert(0, FAZ1)
from tb_client import load_env  # noqa: E402
import loadtest as lt  # noqa: E402  (prom_snapshot, cpu_snapshot yardımcıları)


def gather(base, prev, ncpu, clk):
    snap = lt.prom_snapshot(base)
    if not snap:
        return None, prev, {}
    now = time.monotonic()
    cpu = lt.cpu_snapshot()
    heap_used = lt.prom_sum(snap, "jvm_memory_used_bytes", 'area="heap"')
    heap_max = max([v for k, v in snap.items() if k.startswith("jvm_memory_max_bytes") and 'area="heap"' in k] or [0])
    values = {
        "cpu_cores_used": round(snap.get("process_cpu_usage", 0.0) * ncpu, 3),
        "heap_used_mb": round(heap_used / 1e6, 1),
        "heap_used_pct": round(100.0 * heap_used / heap_max, 1) if heap_max > 0 else 0.0,
        "threads_live": int(snap.get("jvm_threads_live_threads", 0)),
        "db_pool_active": int(lt.prom_sum(snap, "hikaricp_connections_active")),
        "db_pool_pending": int(lt.prom_sum(snap, "hikaricp_connections_pending")),
    }
    ok_n = lt.prom_sum(snap, "ruleEngine_Main_seconds_count", 'status="successful"')
    ok_s = lt.prom_sum(snap, "ruleEngine_Main_seconds_sum", 'status="successful"')
    bad_n = (lt.prom_sum(snap, "ruleEngine_Main_seconds_count", 'status="failed"')
             + lt.prom_sum(snap, "ruleEngine_Main_seconds_count", 'status="timeout"'))
    gc_s = lt.prom_sum(snap, "jvm_gc_pause_seconds_sum")
    state = {"t": now, "ok_n": ok_n, "ok_s": ok_s, "bad_n": bad_n, "gc_s": gc_s, "sys": cpu["sys"]}
    if prev and ok_n >= prev["ok_n"]:        # servis yeniden başlayınca sayaçlar sıfırlanır: o örnekte türev yazılmaz
        dt = max(now - prev["t"], 1e-6)
        values["re_msgs_per_s"] = round((ok_n - prev["ok_n"]) / dt, 2)
        values["re_failed_per_s"] = round((bad_n - prev["bad_n"]) / dt, 2)
        d_n = ok_n - prev["ok_n"]
        values["re_mean_ms"] = round((ok_s - prev["ok_s"]) / d_n * 1000, 2) if d_n > 0 else 0.0
        values["gc_pause_ms_per_s"] = round((gc_s - prev["gc_s"]) / dt * 1000, 2)
        machine = (cpu["sys"] - prev["sys"]) / clk / dt
        values["other_cores"] = round(max(0.0, machine - values["cpu_cores_used"]), 3)
    return values, state, snap


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=float, default=5.0)
    ap.add_argument("--duration", type=float, default=0.0, help="0 = sonsuz")
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args()
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    base = env["TB_URL"].rstrip("/")
    with open(os.path.join(HERE, "data", "monitor_token.local"), encoding="utf-8") as fh:
        token = fh.read().strip()
    ncpu, clk = os.cpu_count() or 1, os.sysconf("SC_CLK_TCK")

    prev, end = None, (time.time() + args.duration) if args.duration else None
    while True:
        started = time.time()
        values, prev, _ = gather(base, prev, ncpu, clk)
        if values:
            body = json.dumps({"ts": int(time.time() * 1000), "values": values}).encode()
            req = urllib.request.Request(f"{base}/api/v1/{token}/telemetry", data=body, method="POST",
                                         headers={"Content-Type": "application/json"})
            try:
                urllib.request.urlopen(req, timeout=10).read()
            except Exception as err:  # noqa: BLE001
                print("yazma hatası:", err, flush=True)
            print(time.strftime("%H:%M:%S"), json.dumps(values), flush=True)
        else:
            print("Prometheus uç noktası okunamadı", flush=True)
        if args.once or (end and time.time() >= end):
            break
        time.sleep(max(0.0, args.interval - (time.time() - started)))


if __name__ == "__main__":
    main()
