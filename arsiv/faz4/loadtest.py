"""Faz 4 -- taban platform için yük + uçtan uca gecikme ölçümü.

Ne ölçer?  Cihaz (MQTT) -> taşıma katmanı -> kural motoru / calculated field -> kayıt -> WebSocket ile arayüze itme.
  * Gecikme   : mesajın zaman damgası = gönderim anı (ms). WebSocket aboneliğine bildirim ulaştığında
                gecikme = varış anı - zaman damgası. Aynı makinede (aynı saat) olduğu için saat farkı yoktur.
                Ham anahtar (temperature) ve türetilmiş anahtar (k1_zscore / zscore) ayrı ayrı ölçülür.
  * Tamlık    : pencerede gönderilen mesaj sayısına karşı REST ile sayılan kayıt (COUNT) ve WS ile alınan bildirim.
  * Verim     : sunucunun işleyebildiği hız (hedef hızda tamlık ve gecikme bozulmuyorsa "kaldırıyor" demektir).
  * Kaynak    : /proc üzerinden taban platform JVM, PostgreSQL ve üretecin CPU'su; Prometheus'tan heap, GC.
Açık döngü (open-loop): gönderim takvimi sunucu yavaşlasa bile sabit kalır (koordine edilmiş kaçınma yapmaz);
üretecin takvimden sapması (gen_lag) ayrıca raporlanır, üreteç doyarsa koşu "generator_limited" işaretlenir.

Kullanım (WSL):
  bash ../faz1/wsl-run.sh loadtest.py --paths min,root,k1,cf --rates 20,50,100 --devices 20 --duration 30
Her koşu results/runs.jsonl dosyasına bir satır ekler.
"""
import argparse
import json
import math
import multiprocessing as mp
import os
import random
import sys
import threading
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, HERE)
sys.path.insert(0, FAZ1)
from ttyt_client import TB, load_env  # noqa: E402
import paho.mqtt.client as mqtt  # noqa: E402
import websocket  # noqa: E402

MQTT_HOST, MQTT_PORT = "127.0.0.1", 1883
CLK = os.sysconf("SC_CLK_TCK")
NCPU = os.cpu_count() or 1


# ------------------------------------------------------------------ CPU / Prometheus örnekleyici
def _read(path):
    with open(path, "rb") as fh:
        return fh.read()


def find_pids():
    tb_pid, pg = None, []
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            comm = _read(f"/proc/{entry}/comm").decode().strip()
            if comm == "postgres":
                pg.append(int(entry))
            elif comm == "java":
                cmd = _read(f"/proc/{entry}/cmdline").replace(b"\0", b" ").decode(errors="ignore")
                if "thingsboard" in cmd:
                    tb_pid = int(entry)
        except OSError:
            continue
    return tb_pid, pg


def proc_jiffies(pid):
    try:
        rest = _read(f"/proc/{pid}/stat").decode()
        rest = rest[rest.rfind(")") + 2:].split()
        return int(rest[11]) + int(rest[12])
    except (OSError, IndexError, ValueError):
        return 0


def cpu_snapshot(gen_pids=None):
    tb_pid, pg = find_pids()
    fields = [int(x) for x in _read("/proc/stat").decode().splitlines()[0].split()[1:]]
    busy = sum(fields[0:3]) + sum(fields[5:8])   # user nice system irq softirq steal (idle ve iowait hariç)
    gen = sum(proc_jiffies(p) for p in (gen_pids or [os.getpid()])) / CLK
    return {"t": time.monotonic(), "tb": proc_jiffies(tb_pid) if tb_pid else 0, "pg": sum(proc_jiffies(p) for p in pg),
            "sys": busy, "gen": gen, "tb_pid": tb_pid}


def cpu_cores(a, b):
    dt = max(b["t"] - a["t"], 1e-9)          # tekdüze saat: VM duraklamaları jiffy'lerle uyumlu sayılır
    tb_c = (b["tb"] - a["tb"]) / CLK / dt
    gen_c = (b["gen"] - a["gen"]) / dt
    machine = (b["sys"] - a["sys"]) / CLK / dt
    # PostgreSQL süreçleri gelip gittiği için süreç bazında toplam güvenilmez; "diğer" = makine - TB - üreteç (çoğunlukla PostgreSQL)
    return {"tb_cores": round(tb_c, 3), "generator_cores": round(gen_c, 3), "machine_cores_busy": round(machine, 3),
            "other_cores": round(max(0.0, machine - tb_c - gen_c), 3), "logical_cpus": NCPU}


def prom_snapshot(base):
    try:
        text = urllib.request.urlopen(base + "/actuator/prometheus", timeout=10).read().decode()
    except Exception:  # noqa: BLE001
        return {}
    out = {}
    for line in text.splitlines():
        if not line or line[0] == "#":
            continue
        name, _, value = line.rpartition(" ")
        try:
            out[name] = float(value)
        except ValueError:
            pass
    return out


def prom_sum(snap, prefix, must=""):
    return sum(v for k, v in snap.items() if k.startswith(prefix) and must in k)


COUNTER_SUFFIX = ("_count", "_sum", "_total")


def rule_engine_stats(delta):
    """Kural motoru istatistikleri (ruleEngine_<kuyruk>_seconds_{count,sum}{status=...}) -> durum başına sayı ve ortalama süre."""
    out = {}
    for key, val in delta.items():
        base, _, labels = key.partition("{")
        if not (base.startswith("ruleEngine_") and base.endswith(("_seconds_count", "_seconds_sum"))):
            continue
        queue = base[len("ruleEngine_"):].rsplit("_seconds_", 1)[0]
        status = labels.split('status="', 1)[1].split('"', 1)[0] if 'status="' in labels else "?"
        slot = out.setdefault(f"{queue}/{status}", {"count": 0.0, "sum_s": 0.0})
        if base.endswith("_count"):
            slot["count"] += val
        else:
            slot["sum_s"] += val
    return {k: {"count": int(v["count"]), "mean_ms": round(v["sum_s"] / v["count"] * 1000, 2) if v["count"] else None}
            for k, v in out.items()}


def prom_delta(a, b):
    """İki anlık görüntü arasında değişen sayaç serileri (ham, sonradan süzülür)."""
    out = {}
    for key, val in b.items():
        base = key.split("{", 1)[0]
        if base.endswith(COUNTER_SUFFIX):
            d = val - a.get(key, 0.0)
            if d:
                out[key] = round(d, 6)
    return out


# ------------------------------------------------------------------ WebSocket abonesi
class WsListener:
    def __init__(self, base, jwt, subs, mode="latest", debug=False):
        self.url = base.replace("http", "ws", 1) + "/api/ws"
        self.jwt, self.subs, self.mode, self.debug = jwt, subs, mode, debug
        self.events = []          # (varış_s, abonelik_no, anahtar, ts_ms)
        self.gaps = []            # (boşluk_sn, bitiş_anı): ardışık iki WS çerçevesi arası >1 sn
        self.last_frame = None
        self.ready = set()
        self.errors = []
        self.raw_samples = []
        self.closed = False
        self.close_info = None
        self.app = websocket.WebSocketApp(self.url, on_open=self._on_open, on_message=self._on_message,
                                          on_error=self._on_error, on_close=self._on_close)
        self.thread = threading.Thread(target=self.app.run_forever,
                                       kwargs={"ping_interval": 20, "ping_timeout": 10}, daemon=True)

    def start(self):
        self.thread.start()

    def _cmd(self, cid, dev_id, keys):
        cmd = {"type": "TIMESERIES", "cmdId": cid, "entityType": "DEVICE", "entityId": dev_id, "keys": ",".join(keys)}
        if self.mode == "latest":
            cmd["scope"] = "LATEST_TELEMETRY"
        else:
            cmd.update({"startTs": int(time.time() * 1000), "timeWindow": 3600000, "interval": 1000,
                        "limit": 5000, "agg": "NONE"})
        return cmd

    def _on_open(self, ws):
        cmds = [self._cmd(cid, dev_id, keys) for cid, (dev_id, keys) in self.subs.items()]
        ws.send(json.dumps({"authCmd": {"cmdId": 0, "token": self.jwt}, "cmds": cmds}))

    def _on_message(self, ws, message):
        now = time.time()
        if self.last_frame is not None and now - self.last_frame > 1.0:
            self.gaps.append((round(now - self.last_frame, 2), now))
        self.last_frame = now
        try:
            msg = json.loads(message)
        except ValueError:
            return
        if self.debug and len(self.raw_samples) < 6:
            self.raw_samples.append(message[:300])
        sid = msg.get("subscriptionId")
        if msg.get("errorCode"):
            self.errors.append({"sid": sid, "code": msg.get("errorCode"), "msg": msg.get("errorMsg")})
        if sid is None:
            return
        self.ready.add(sid)
        data = msg.get("data")
        if data:
            for key, arr in data.items():
                for item in arr:
                    self.events.append((now, sid, key, int(item[0])))

    def _on_error(self, ws, error):
        self.errors.append({"ws_error": str(error)[:200]})

    def _on_close(self, ws, code, reason):
        self.closed = True
        self.close_info = {"code": code, "reason": str(reason)[:120], "t": time.time()}

    def wait_ready(self, timeout=15):
        end = time.time() + timeout
        while time.time() < end:
            if len(self.ready) >= len(self.subs) or self.errors:
                break
            time.sleep(0.1)
        return len(self.ready) >= len(self.subs)

    def stop(self):
        try:
            self.app.close()
        except Exception:  # noqa: BLE001
            pass


# ------------------------------------------------------------------ MQTT yayıncı
class Publishers:
    def __init__(self, names, tokens, global_idx=None):
        self.clients, self.acks, self.connected = [], [], 0
        self.lock = threading.Lock()
        global_idx = global_idx or list(range(len(names)))
        for i, name in enumerate(names):
            c = mqtt.Client(client_id=f"lt{os.getpid()}-{global_idx[i]}", clean_session=True)
            c.username_pw_set(tokens[name])
            c.max_inflight_messages_set(5000)
            c.max_queued_messages_set(0)
            c.on_connect = self._on_connect
            c.on_publish = (lambda cl, ud, mid, idx=global_idx[i]: self.acks.append((idx, mid, time.time())))
            c.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
            c.loop_start()
            self.clients.append(c)

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            with self.lock:
                self.connected += 1

    def wait_connected(self, timeout=20):
        end = time.time() + timeout
        while time.time() < end and self.connected < len(self.clients):
            time.sleep(0.05)
        return self.connected == len(self.clients)

    def close(self):
        for c in self.clients:
            c.loop_stop()
            c.disconnect()


# ------------------------------------------------------------------ yardımcılar
def pct(sorted_vals, p):
    if not sorted_vals:
        return None
    k = max(0, min(len(sorted_vals) - 1, math.ceil(p / 100 * len(sorted_vals)) - 1))
    return round(sorted_vals[k], 2)


def lat_stats(values):
    v = sorted(values)
    if not v:
        return {"n": 0}
    return {"n": len(v), "mean": round(sum(v) / len(v), 2), "p50": pct(v, 50), "p90": pct(v, 90),
            "p95": pct(v, 95), "p99": pct(v, 99), "max": round(v[-1], 2)}


def rest_counts(tb, devices, keys, start_ms, end_ms):
    """Pencere içindeki kayıt sayısı. agg=NONE ile ham satırlar sayılır: COUNT toplulaştırması, aynı anahtarda
    tam sayı ve ondalık değer karışırsa (TBEL'in 0.0'ı tam sayı yazması gibi) yanlış sayıyor (Faz 4'te yakalandı)."""
    totals = {k: 0 for k in keys}
    for dev in devices:
        q = (f"/api/plugins/telemetry/DEVICE/{dev['id']}/values/timeseries?keys={','.join(keys)}"
             f"&startTs={start_ms}&endTs={end_ms}&agg=NONE&limit=100000")
        reply = tb.req("GET", q, timeout=120)
        for k in keys:
            totals[k] += len({int(item["ts"]) for item in reply.get(k, [])})
    return totals


def wait_idle(max_s=120, thresh=0.3):
    """Önceki koşunun artığı bitene kadar bekle (TB CPU'su sakinleşsin)."""
    end = time.time() + max_s
    while time.time() < end:
        a = cpu_snapshot()
        time.sleep(3)
        b = cpu_snapshot()
        if cpu_cores(a, b)["tb_cores"] < thresh:
            return True
    return False


# ------------------------------------------------------------------ yayıncı süreçleri (çoklu süreç: GIL sınırını aşmak için)
def publisher_worker(conn, names, dev_idx, tokens, rate, warmup, duration, seed):
    """Bir alt süreç: kendi cihaz dilimine açık döngülü (open-loop) sabit hızda MQTT QoS1 yayını yapar."""
    pubs = Publishers(names, tokens, dev_idx)
    conn.send(("ready", pubs.wait_connected(), os.getpid()))
    wall_start = conn.recv()
    rng = random.Random(seed)
    n = len(names)
    total = int((warmup + duration) * rate)
    first_meas = int(warmup * rate)
    sent, lags, stalls = [], [], []
    last_ts = [0] * n
    t0 = time.perf_counter() + (wall_start - time.time())
    for k in range(total):
        due = t0 + k / rate
        now = time.perf_counter()
        if now < due:
            time.sleep(due - now)
        lag = time.perf_counter() - due
        if lag > 0.25:
            stalls.append((k, round(lag * 1000)))
        di = k % n
        t_send = time.time()
        ts = int(t_send * 1000)
        if ts <= last_ts[di]:
            ts = last_ts[di] + 1
        last_ts[di] = ts
        value = 20.0 + 3.0 * math.sin(2 * math.pi * t_send / 86400.0) + rng.gauss(0, 0.3)
        payload = '{"ts":%d,"values":{"temperature":%.3f}}' % (ts, value)
        info = pubs.clients[di].publish("v1/devices/me/telemetry", payload, qos=1)
        sent.append((dev_idx[di], ts, info.mid, t_send))
        if k >= first_meas:
            lags.append(lag * 1000)
    end = time.time() + 30                       # PUBACK'ların gelmesini bekle
    while len(pubs.acks) < len(sent) and time.time() < end:
        time.sleep(0.1)
    pubs.close()
    conn.send(("done", sent, lags, stalls, list(pubs.acks)))
    conn.close()


def pick_procs(rate, n_dev, per_proc=700):
    """Yayıncı süreç sayısı: süreç başına ~700 ileti/sn; cihaz sayısını bölen en küçük değer."""
    want = max(1, math.ceil(rate / per_proc))
    for p in range(want, n_dev + 1):
        if n_dev % p == 0:
            return p
    return n_dev


# ------------------------------------------------------------------ tek koşu
def run_one(tb, env, ids, tokens, path, rate, n_dev, duration, warmup, ws_mode, debug, procs=0, settle_max=90, seed=1):
    spec = ids[path]
    devices = spec["devices"][:n_dev]
    keys = spec["keys"]
    names = [d["name"] for d in devices]
    base = env["TB_URL"].rstrip("/")
    procs = procs or pick_procs(rate, n_dev)

    idle_ok = wait_idle()
    # 1) yayıncı süreçleri iş parçacığı açılmadan önce çatallanır (fork güvenliği)
    ctx = mp.get_context("fork")
    parts = [list(range(w, n_dev, procs)) for w in range(procs)]
    workers = []
    for w in range(procs):
        parent, child = ctx.Pipe()
        proc = ctx.Process(target=publisher_worker, daemon=True, args=(
            child, [names[i] for i in parts[w]], parts[w], tokens, rate * len(parts[w]) / n_dev,
            warmup, duration, seed + w))
        proc.start()
        workers.append((proc, parent))
    # 2) WebSocket abonelikleri
    subs = {i + 1: (d["id"], keys) for i, d in enumerate(devices)}
    ws = WsListener(base, tb.token, subs, mode=ws_mode, debug=debug)
    ws.start()
    ws_ok = ws.wait_ready()
    ready = [parent.recv() for _, parent in workers]
    gen_pids = [os.getpid()] + [r[2] for r in ready]
    if not ws_ok or not all(r[1] for r in ready):
        for proc, _ in workers:
            proc.terminate()
        ws.stop()
        raise RuntimeError(f"hazırlık başarısız: ws={ws_ok} {ws.errors[:3]} mqtt={[r[1] for r in ready]}")

    # 3) başlat: ortak mutlak başlangıç anı
    hb_stalls, clock_steps, hb_stop = [], [], threading.Event()

    def heartbeat():
        """İki şeyi ayırır: (1) tekdüze saatle ölçülen süreç duraklamaları, (2) duvar saatinin atlaması.
        Duvar saati atlarsa (WSL2 saat eşitlemesi) atlama anında uçuşta olan iletilerin gecikmesi sahte şişer;
        bu iletiler gecikme istatistiğinden çıkarılır (sayıları raporlanır)."""
        off = time.time() - time.monotonic()
        nxt = time.monotonic() + 0.02
        while not hb_stop.is_set():
            time.sleep(max(0.0, nxt - time.monotonic()))
            late = time.monotonic() - nxt
            now_off = time.time() - time.monotonic()
            if late > 0.15:
                hb_stalls.append((round(time.time(), 3), round(late * 1000)))
            if abs(now_off - off) > 0.25:
                clock_steps.append((time.time(), now_off - off))
            off = now_off
            nxt = time.monotonic() + 0.02
    threading.Thread(target=heartbeat, daemon=True).start()
    prom0 = prom_snapshot(base)
    wall_start = time.time() + 1.0
    for _, parent in workers:
        parent.send(wall_start)
    win_start = wall_start + warmup
    win_end = win_start + duration
    win_start_ms, win_end_ms = int(win_start * 1000), int(win_end * 1000)
    time.sleep(max(0.0, win_start - time.time()))
    cpu_a = cpu_snapshot(gen_pids)
    time.sleep(max(0.0, win_end - time.time()))
    cpu_b = cpu_snapshot(gen_pids)
    results = [parent.recv() for _, parent in workers]
    for proc, _ in workers:
        proc.join(timeout=10)
    sent = [s for r in results for s in r[1]]
    lags = [x for r in results for x in r[2]]
    stalls = [x for r in results for x in r[3]]
    all_acks = [a for r in results for a in r[4]]
    wall0 = wall_start
    t_last_send = max(s[3] for s in sent)
    send_wall = t_last_send - wall_start

    # sonuçların oturmasını bekle: WS olayları ve REST sayacı durulana kadar
    final_key = keys[-1]
    meas = [s for s in sent if win_start_ms <= s[1] < win_end_ms]
    prev_count, stable, count_hist = -1, 0, []
    settle_end = time.time() + settle_max
    while time.time() < settle_end:
        time.sleep(2.5)
        cnt = rest_counts(tb, devices, [final_key], win_start_ms, win_end_ms)[final_key]
        count_hist.append((round(time.time() - t_last_send, 1), cnt))
        if cnt >= len(meas) and prev_count == cnt:
            break
        if cnt == prev_count:
            stable += 1
            if stable >= 3:
                break
        else:
            stable = 0
        prev_count = cnt
    prom1 = prom_snapshot(base)
    rest_final = rest_counts(tb, devices, keys, win_start_ms, win_end_ms)
    time.sleep(0.5)
    hb_stop.set()
    events = list(ws.events)
    ws_gaps = [(g, round(t - win_start, 2)) for g, t in ws.gaps if win_start - 5 <= t <= win_end + 20]
    hb = [(round(t - win_start, 2), late) for t, late in hb_stalls if win_start - 5 <= t <= win_end + 20]
    ws_errors = list(ws.errors)
    raw_samples = list(ws.raw_samples)
    ws_close = dict(ws.close_info, t=round(ws.close_info["t"] - win_start, 2)) if ws.close_info else None
    ws.stop()

    # --- WS gecikmeleri
    steps = list(clock_steps)

    def spans_clock_step(ts_ms, recv_s):
        return any(ts_ms / 1000.0 <= t_step <= recv_s for t_step, _ in steps)

    seen, per_key = set(), {k: [] for k in keys}
    got = {k: 0 for k in keys}
    excluded = {k: 0 for k in keys}
    last_recv = {k: 0.0 for k in keys}
    worst = []
    for recv, sid, key, ts in events:
        if key not in per_key or ts < win_start_ms or ts >= win_end_ms:
            continue
        ident = (sid, key, ts)
        if ident in seen:
            continue
        seen.add(ident)
        got[key] += 1
        last_recv[key] = max(last_recv[key], recv)
        if spans_clock_step(ts, recv):
            excluded[key] += 1
            continue
        lat = recv * 1000.0 - ts
        per_key[key].append(lat)
        worst.append((lat, key, sid, ts - win_start_ms))
    worst.sort(reverse=True)
    top_events = [{"lat_ms": round(w[0]), "key": w[1], "dev": w[2], "sent_at_ms_into_window": w[3]} for w in worst[:5]]
    n_meas = len(meas)
    key_res = {}
    for k in keys:
        key_res[k] = {
            "rest_count": rest_final[k], "rest_ratio": round(rest_final[k] / n_meas, 4) if n_meas else None,
            "ws_count": got[k], "ws_ratio": round(got[k] / n_meas, 4) if n_meas else None,
            "latency_ms": lat_stats(per_key[k]), "excluded_by_clock_step": excluded[k],
            "drain_s": round(max(0.0, last_recv[k] - t_last_send), 2) if got[k] else None,
        }

    # --- PUBACK gecikmesi
    send_t = {(s[0], s[2]): s[3] for s in meas}
    ack_lat = [(t - send_t[(i, mid)]) * 1000 for i, mid, t in all_acks if (i, mid) in send_t]

    g0 = prom_sum(prom0, "jvm_memory_used_bytes", 'area="heap"')
    g1 = prom_sum(prom1, "jvm_memory_used_bytes", 'area="heap"')
    gc_n = prom_sum(prom1, "jvm_gc_pause_seconds_count") - prom_sum(prom0, "jvm_gc_pause_seconds_count")
    gc_s = prom_sum(prom1, "jvm_gc_pause_seconds_sum") - prom_sum(prom0, "jvm_gc_pause_seconds_sum")
    lag_s = sorted(lags)
    gen = cpu_cores(cpu_a, cpu_b)
    pdelta = prom_delta(prom0, prom1)
    result = {
        "path": path, "rate_target": rate, "devices": n_dev, "per_device_rate": round(rate / n_dev, 2),
        "duration_s": duration, "warmup_s": warmup, "ws_mode": ws_mode,
        "sent_total": len(sent), "sent_measured": n_meas,
        "achieved_rate": round(n_meas / max(duration, 1e-9), 2),
        "gen_lag_ms": {"p50": pct(lag_s, 50), "p99": pct(lag_s, 99), "max": round(lag_s[-1], 2) if lag_s else None},
        "procs": procs,
        "generator_limited": bool(pct(lag_s, 99) and pct(lag_s, 99) > 25) or gen["generator_cores"] / procs > 0.9,
        "puback_ms": lat_stats(ack_lat), "keys": key_res, "final_key": final_key,
        "cpu": gen, "heap_used_mb_start": round(g0 / 1e6, 1), "heap_used_mb_end": round(g1 / 1e6, 1),
        "gc_pauses": int(gc_n), "gc_pause_total_ms": round(gc_s * 1000, 1),
        "settle_poll": count_hist[-6:], "idle_before": idle_ok, "ws_errors": ws_errors[:5],
        "send_stalls_over_250ms": stalls[:10], "top_latency_events": top_events,
        "client_stalls_ms": hb[:10], "ws_frame_gaps_over_1s": ws_gaps[:10],
        "clock_steps_s": [(round(t - win_start, 2), round(d, 3)) for t, d in steps][:10],
        "ws_closed": ws_close, "ws_frames": len(events),
        "rule_engine": rule_engine_stats(pdelta),
        "prom_delta": {k: v for k, v in pdelta.items() if not k.startswith(("cache_", "tasks_scheduled", "spring_", "http_server"))},
        "t_start": round(wall0, 3), "send_wall_s": round(send_wall, 2),
    }
    if debug:
        result["ws_raw_samples"] = raw_samples
    return result


def short(res):
    fk = res["final_key"]
    raw = res["keys"]["temperature"]
    fin = res["keys"][fk]
    lat = fin["latency_ms"]
    return (f"{res['path']:<5} hedef={res['rate_target']:>5}/sn ({res['per_device_rate']}/cihaz)  "
            f"ham: kayıt {raw['rest_ratio']:.1%} ws {raw['ws_ratio']:.1%} p50={raw['latency_ms'].get('p50')} p99={raw['latency_ms'].get('p99')} ms | "
            f"{fk}: kayıt {fin['rest_ratio']:.1%} ws {fin['ws_ratio']:.1%} p50={lat.get('p50')} p99={lat.get('p99')} ms | "
            f"TB={res['cpu']['tb_cores']} çekirdek, üreteç={res['cpu']['generator_cores']}"
            f"{'  [ÜRETEÇ SINIRLI]' if res['generator_limited'] else ''}")


def saturated(res):
    fin = res["keys"][res["final_key"]]
    raw = res["keys"]["temperature"]
    p95 = fin["latency_ms"].get("p95")
    p95 = 1e9 if p95 is None else p95
    drain = fin["drain_s"] if fin["drain_s"] is not None else 999
    return (raw["rest_ratio"] or 0) < 0.95 or drain > 20 or p95 > 5000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", default="min,root,k1,cf")
    ap.add_argument("--rates", default="20,50,100,200,400,800")
    ap.add_argument("--devices", type=int, default=20)
    ap.add_argument("--duration", type=float, default=30)
    ap.add_argument("--warmup", type=float, default=5)
    ap.add_argument("--procs", type=int, default=0, help="yayıncı süreç sayısı (0 = otomatik)")
    ap.add_argument("--ws-mode", default="latest", choices=["latest", "window"])
    ap.add_argument("--out", default=os.path.join(HERE, "results", "runs.jsonl"))
    ap.add_argument("--label", default="ana")
    ap.add_argument("--debug", action="store_true")
    ap.add_argument("--stop-when-saturated", action="store_true")
    ap.add_argument("--skip-existing", action="store_true")
    args = ap.parse_args()

    env = load_env(os.path.join(FAZ1, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids_load.json"), encoding="utf-8") as fh:
        ids = json.load(fh)
    with open(os.path.join(HERE, "data", "tokens_load.local.json"), encoding="utf-8") as fh:
        tokens = json.load(fh)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    done = set()
    if args.skip_existing and os.path.exists(args.out):
        with open(args.out, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                done.add((r.get("label"), r["path"], r["rate_target"], r["devices"]))

    rates = [float(x) if "." in x else int(x) for x in args.rates.split(",")]
    for path in args.paths.split(","):
        sat_count = 0
        for rate in rates:
            if (args.label, path, rate, args.devices) in done:
                print("atlandı (var):", path, rate)
                continue
            res = run_one(tb, env, ids, tokens, path, rate, args.devices, args.duration, args.warmup,
                          args.ws_mode, args.debug, procs=args.procs)
            res["label"] = args.label
            with open(args.out, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(res, ensure_ascii=False) + "\n")
            print(short(res), flush=True)
            sat_count = sat_count + 1 if saturated(res) else 0
            if args.stop_when_saturated and sat_count >= 2:
                print(f"  -> {path} yolu art arda iki hızda doydu, daha yüksek hızlar atlanıyor", flush=True)
                break


if __name__ == "__main__":
    main()
