"""Faz 1 -- Etiketli sentetik sıcaklık verisi üretir.

Sinyal: günlük mevsimsellik (sinüs) + Gauss gürültüsü + enjekte edilmiş anomaliler.
Her örnek için gerçek (ground truth) etiket vardır; böylece tespit başarısı ölçülebilir.

Çıktılar (--out klasörü, varsayılan data/):
  dataset.csv : seq,ts_ms,temperature,label,type
  events.json : anomali olayları (tür, başlangıç/bitiş indeksi ve zamanı, parametre)

Kullanım:
  python3 generate_data.py                                   # veri seti A (Faz 1'de kullanılan; varsayılanlar)
  python3 generate_data.py --out data_b --seed 777 --noise 0.4 --amp 3.0 --phase-h 5   # Faz 2 "held-out" veri seti B
Mevcut bir veri setinin üzerine yazmayı --force olmadan reddeder.
Aynı parametrelerle aynı veri üretilir (zaman damgaları hariç: son örnek "şimdi"ye hizalanır).
"""
import argparse
import csv
import json
import math
import os
import random
import time

HERE = os.path.dirname(os.path.abspath(__file__))

STEP_S = 60                      # örnekleme aralığı: 1 dakika
DAYS = 3
N = DAYS * 24 * 3600 // STEP_S   # 4320 örnek
WARMUP = 120                     # ilk örneklerde anomali yok
TAIL_FREE = 200                  # son örneklerde anomali yok

# (tür, adet, uzunluk aralığı [örnek], parametre aralığı)
PLAN = [
    ("spike",       6, (1, 2),    (1.5, 3.5)),  # +/- °C ani sıçrama
    ("level_shift", 4, (45, 90),  (1.5, 2.5)),  # °C kalıcı kayma
    ("drift",       3, (60, 120), (2.5, 4.0)),  # sıfırdan bu değere doğrusal artış
    ("stuck",       3, (30, 60),  (0.0, 0.0)),  # sensör donması (sabit değer)
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data", help="çıktı klasörü (faz1/ altında)")
    ap.add_argument("--seed", type=int, default=20261121)
    ap.add_argument("--base", type=float, default=22.0, help="taban sıcaklık (°C)")
    ap.add_argument("--amp", type=float, default=4.0, help="günlük salınım genliği (°C)")
    ap.add_argument("--noise", type=float, default=0.3, help="gürültü std (°C)")
    ap.add_argument("--phase-h", type=float, default=8.0, help="salınımın faz kayması (saat)")
    ap.add_argument("--h2", type=float, default=0.0, help="ikinci harmonik genliği (°C); mevsimselliği sinüsten saptırır")
    ap.add_argument("--force", action="store_true", help="mevcut veri setinin üzerine yaz")
    args = ap.parse_args()

    out = os.path.join(HERE, args.out)
    if os.path.exists(os.path.join(out, "dataset.csv")) and not args.force:
        raise SystemExit(f"{args.out}/dataset.csv zaten var; üzerine yazmak için --force kullan "
                         f"(platformdaki mevcut veriyle zaman damgaları uyumsuz kalır).")
    os.makedirs(out, exist_ok=True)

    def seasonal(i):
        t = i * STEP_S
        v = args.base + args.amp * math.sin(2 * math.pi * (t - args.phase_h * 3600) / 86400.0)
        if args.h2:
            v += args.h2 * math.sin(2 * 2 * math.pi * (t - args.phase_h * 3600) / 86400.0 + 1.0)
        return v

    rng = random.Random(args.seed)

    # 1) olay listesi ve yerleşim: alanı eşit dilimlere böl, her olayı bir dilime koy (çakışma yok)
    specs = []
    for kind, count, (lmin, lmax), (pmin, pmax) in PLAN:
        for _ in range(count):
            specs.append({
                "type": kind,
                "length": rng.randint(lmin, lmax),
                "param": round(rng.uniform(pmin, pmax), 2) * (rng.choice([-1, 1]) if kind == "spike" else 1),
            })
    rng.shuffle(specs)
    seg = (N - WARMUP - TAIL_FREE) // len(specs)
    for k, spec in enumerate(specs):
        room = seg - spec["length"] - 60
        spec["start"] = WARMUP + k * seg + rng.randint(0, max(room, 0))
        spec["end"] = spec["start"] + spec["length"]  # son indeks (dahil değil)

    # 2) sinyal + gürültü
    values = [seasonal(i) + rng.gauss(0.0, args.noise) for i in range(N)]
    labels = [0] * N
    kinds = [""] * N

    # 3) anomalileri uygula
    for spec in sorted(specs, key=lambda s: s["start"]):
        s, e, kind, p = spec["start"], spec["end"], spec["type"], spec["param"]
        frozen = values[s - 1]
        for j, i in enumerate(range(s, e)):
            if kind == "spike":
                values[i] += p
            elif kind == "level_shift":
                values[i] += p
            elif kind == "drift":
                values[i] += p * (j + 1) / spec["length"]
            elif kind == "stuck":
                values[i] = frozen
            labels[i] = 1
            kinds[i] = kind

    # 4) zaman damgaları: son örnek = şu an (dakikaya yuvarlanmış)
    end_ms = int(time.time()) // 60 * 60 * 1000
    ts = [end_ms - (N - 1 - i) * STEP_S * 1000 for i in range(N)]

    with open(os.path.join(out, "dataset.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["seq", "ts_ms", "temperature", "label", "type"])
        for i in range(N):
            w.writerow([i, ts[i], f"{values[i]:.3f}", labels[i], kinds[i]])

    events = [{
        "id": k + 1, "type": s["type"], "param": s["param"],
        "start_idx": s["start"], "end_idx": s["end"],
        "start_ts": ts[s["start"]], "end_ts": ts[s["end"] - 1],
    } for k, s in enumerate(sorted(specs, key=lambda s: s["start"]))]
    with open(os.path.join(out, "events.json"), "w", encoding="utf-8") as fh:
        json.dump({"step_s": STEP_S, "n": N, "seed": args.seed, "noise": args.noise, "amp": args.amp,
                   "base": args.base, "phase_h": args.phase_h, "h2": args.h2, "events": events}, fh, indent=2)

    print(f"{N} örnek ({DAYS} gün, {STEP_S} sn aralık), {len(events)} anomali olayı, "
          f"{sum(labels)} etiketli örnek (%{100.0 * sum(labels) / N:.1f})  [seed={args.seed}, noise={args.noise}, "
          f"amp={args.amp}, phase={args.phase_h} sa]")
    for ev in events:
        print(f"  #{ev['id']:>2} {ev['type']:<11} idx {ev['start_idx']:>4}-{ev['end_idx'] - 1:<4} "
              f"({ev['end_idx'] - ev['start_idx']:>3} örnek) param={ev['param']}")


if __name__ == "__main__":
    main()
