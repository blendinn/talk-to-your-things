"""Faz 3 -- Akıllı Kampüs için etiketli sentetik telemetri üretir (12 cihaz, 4 gün, 10 dk aralık).

Davranış: doluluk profili (ders binası, laboratuvar, yurt) enerji, su, sıcaklık ve CO2'yi sürer. İzlenen üç sinyalde
(temperature, power_kw, flow_lpm) önceden belirlenmiş anomaliler enjekte edilir ve etiketlenir.
Tüm günler hafta içi gibi simüle edilir (hafta sonu etkisi yok; bilinen sınırlama).

Çıktılar (--out klasörü, varsayılan data/):
  devices.json  : cihaz listesi (ad, bina, tür, profil)
  samples.csv   : device,idx,ts_ms,key,value,label,type   (etiketler yalnızca izlenen anahtarlarda anlamlıdır)
  events.json   : anomali olayları (cihaz, anahtar, tür, başlangıç/bitiş indeksi, büyüklük)

Kullanım:  python3 campus_sim.py [--out data] [--seed 20261122] [--force]
"""
import argparse
import csv
import json
import math
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import campus_common as cc  # noqa: E402

PROFILES = {  # yerel saate göre (saat, doluluk oranı); 24'te başa sarar
    "lecture": [(0, 0.03), (6, 0.03), (7.5, 0.10), (9, 0.85), (12, 0.85), (12.5, 0.60), (13.5, 0.85), (17, 0.85), (19.5, 0.12), (22, 0.05), (24, 0.03)],
    "lab": [(0, 0.03), (7, 0.03), (9, 0.65), (12, 0.70), (12.5, 0.50), (13.5, 0.70), (17, 0.70), (20, 0.15), (24, 0.03)],
    "dorm": [(0, 0.90), (7, 0.85), (9, 0.35), (12, 0.25), (16, 0.25), (18, 0.45), (21, 0.80), (24, 0.90)],
}

# (cihaz, anahtar, tür, başlangıç idx, uzunluk, büyüklük). Gün başına 144 örnek; ilk gün öğrenme dönemi, olaylar 2. günden sonra.
EVENT_PLAN = [
    ("campus-a-101-env", "temperature", "drift", 300, 24, 3.5),
    ("campus-a-201-env", "temperature", "stuck", 200, 12, 0.0),
    ("campus-b-101-env", "temperature", "level_shift", 350, 18, 2.5),
    ("campus-yurt-101-env", "temperature", "spike", 250, 1, 4.0),
    ("campus-yurt-101-env", "temperature", "spike", 500, 1, -3.5),
    ("campus-a-energy", "power_kw", "spike", 220, 1, 45.0),
    ("campus-a-energy", "power_kw", "level_shift", 380, 18, 20.0),
    ("campus-b-energy", "power_kw", "drift", 330, 30, 28.0),
    ("campus-yurt-energy", "power_kw", "spike", 470, 1, 40.0),
    ("campus-a-water", "flow_lpm", "level_shift", 150, 60, 4.0),
    ("campus-b-water", "flow_lpm", "spike", 280, 1, 25.0),
    ("campus-b-water", "flow_lpm", "spike", 520, 1, 30.0),
    ("campus-yurt-water", "flow_lpm", "level_shift", 400, 36, 6.0),
]


def occupancy(profile, hour):
    pts = PROFILES[profile]
    for (h0, v0), (h1, v1) in zip(pts, pts[1:]):
        if h0 <= hour <= h1:
            return v0 + (v1 - v0) * (hour - h0) / (h1 - h0) if h1 > h0 else v1
    return pts[0][1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data")
    ap.add_argument("--seed", type=int, default=20261122)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--event-shift", type=int, default=0, help="tüm olayların başlangıç indeksini bu kadar örnek kaydır")
    args = ap.parse_args()
    out = os.path.join(HERE, args.out)
    if os.path.exists(os.path.join(out, "samples.csv")) and not args.force:
        raise SystemExit(f"{args.out}/samples.csv zaten var; üzerine yazmak için --force (platformdaki veriyle zaman damgaları uyumsuz kalır).")
    os.makedirs(out, exist_ok=True)

    rng = random.Random(args.seed)
    n = cc.N
    end_ms = int(time.time()) // 600 * 600 * 1000
    ts = [end_ms - (n - 1 - i) * cc.STEP_MIN * 60 * 1000 for i in range(n)]
    local_h = [((t / 3600000.0) + cc.LOCAL_UTC_OFFSET_H) % 24 for t in ts]
    day_index = [int(((t / 3600000.0) + cc.LOCAL_UTC_OFFSET_H) // 24) for t in ts]
    day_factor = {d: 1.0 + rng.gauss(0.0, 0.04) for d in sorted(set(day_index))}
    outdoor = [12.0 + 5.0 * math.sin(2 * math.pi * (h - 9.0) / 24.0) for h in local_h]

    devs = cc.devices()
    bmap = {b["slug"]: b for b in cc.BUILDINGS}
    series = {}  # (device, key) -> değerler
    for d in devs:
        b = bmap[d["slug"]]
        occ = [min(1.0, max(0.0, occupancy(b["profile"], local_h[i]) * day_factor[day_index[i]])) for i in range(n)]
        if d["kind"] == "env":
            cap = b["room_cap"][d["room"]]
            off = 0.4 * d["room"]
            series[(d["name"], "temperature")] = [20.5 + off + 2.0 * occ[i] + 0.06 * (outdoor[i] - 12.0) + rng.gauss(0, 0.25) for i in range(n)]
            series[(d["name"], "humidity")] = [48.0 - 6.0 * occ[i] + rng.gauss(0, 1.0) for i in range(n)]
            series[(d["name"], "co2")] = [430.0 + 650.0 * occ[i] + rng.gauss(0, 15.0) for i in range(n)]
            series[(d["name"], "occupancy")] = [max(0, round(cap * occ[i] * (1 + rng.gauss(0, 0.1)))) for i in range(n)]
        elif d["kind"] == "energy":
            series[(d["name"], "power_kw")] = [
                b["p0"] + b["p1"] * occ[i] + rng.gauss(0, 0.6 + 0.012 * (b["p0"] + b["p1"] * occ[i])) for i in range(n)]
        else:
            series[(d["name"], "flow_lpm")] = [
                max(0.05, b["f0"] + b["f1"] * occ[i] + rng.gauss(0, 0.3 + 0.03 * b["f1"] * occ[i])) for i in range(n)]

    # anomali enjeksiyonu (yalnızca izlenen anahtarlar)
    labels = {k: [0] * n for k in series}
    kinds = {k: [""] * n for k in series}
    events = []
    for k, (dev, key, kind, start, length, mag) in enumerate(EVENT_PLAN, 1):
        start += args.event_shift
        vals = series[(dev, key)]
        frozen = vals[start - 1]
        for j, i in enumerate(range(start, start + length)):
            if kind in ("spike", "level_shift"):
                vals[i] += mag
            elif kind == "drift":
                vals[i] += mag * (j + 1) / length
            elif kind == "stuck":
                vals[i] = frozen
            labels[(dev, key)][i] = 1
            kinds[(dev, key)][i] = kind
        events.append({"id": k, "device": dev, "key": key, "type": kind, "magnitude": mag,
                       "start_idx": start, "end_idx": start + length, "start_ts": ts[start], "end_ts": ts[start + length - 1]})

    # kümülatif sayaçlar anomalili güç/akıştan türetilir
    for d in devs:
        if d["kind"] == "energy":
            acc, vals = 0.0, []
            for p in series[(d["name"], "power_kw")]:
                acc += p * cc.STEP_MIN / 60.0
                vals.append(acc)
            series[(d["name"], "energy_kwh")] = vals
        elif d["kind"] == "water":
            acc, vals = 0.0, []
            for f in series[(d["name"], "flow_lpm")]:
                acc += f * cc.STEP_MIN / 1000.0
                vals.append(acc)
            series[(d["name"], "volume_m3")] = vals
    for k in series:
        labels.setdefault(k, [0] * n)
        kinds.setdefault(k, [""] * n)

    with open(os.path.join(out, "devices.json"), "w", encoding="utf-8") as fh:
        json.dump(devs, fh, indent=2, ensure_ascii=False)
    with open(os.path.join(out, "events.json"), "w", encoding="utf-8") as fh:
        json.dump({"step_min": cc.STEP_MIN, "n": n, "seed": args.seed, "events": events}, fh, indent=2)
    with open(os.path.join(out, "samples.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["device", "idx", "ts_ms", "key", "value", "label", "type"])
        for (dev, key), vals in series.items():
            for i in range(n):
                v = vals[i]
                w.writerow([dev, i, ts[i], key, f"{v:.3f}" if key not in ("occupancy",) else int(v), labels[(dev, key)][i], kinds[(dev, key)][i]])

    print(f"{len(devs)} cihaz, {len(series)} seri, {n} örnek/seri ({cc.DAYS} gün, {cc.STEP_MIN} dk), {len(events)} anomali olayı; seed={args.seed}")
    for e in events:
        print(f"  #{e['id']:>2} {e['device']:<20} {e['key']:<12} {e['type']:<11} idx {e['start_idx']:>3}-{e['end_idx'] - 1:<3} mag={e['magnitude']}")


if __name__ == "__main__":
    main()
