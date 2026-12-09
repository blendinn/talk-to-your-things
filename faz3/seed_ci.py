"""Faz 3 -- K0 ve K1 kampüs F1 sonuçları için çok tohumlu tekrar ve %95 güven aralığı.

Tek koşturmalı S1/S2 sonuçlarını genellemek için simülatör farklı tohumlarla (ve kaydırılmış olay zamanlarıyla)
yeniden çalıştırılır; her veri setinde evaluate_campus_offline.py ile aynı ölçüm yapılır ("tüm seriler" havuzu).
K1 ayarları (campus_common.CAMPUS_OVERRIDES) bu tohumlar görülmeden seçilmiştir.

Kullanım:  python3 seed_ci.py [--seeds 10]
Çıktı: results/seed-ci.md ve .json (geçici veri faz3/data_ci/ altında üretilir ve sonunda silinir)
"""
import argparse
import json
import math
import os
import shutil
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
import evaluate_campus_offline as eco  # noqa: E402  (yolları ve faz1/faz2 içe aktarmalarını kurar)

# t dağılımı, iki yönlü %95 (serbestlik derecesi 1..30)
T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131,
       2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]


def ci95(xs):
    m = statistics.mean(xs)
    if len(xs) < 2:
        return m, 0.0, 0.0
    sd = statistics.stdev(xs)
    return m, sd, T95[min(len(xs) - 1, 30) - 1] * sd / math.sqrt(len(xs))


def score(data_dir):
    series, events = eco.load(data_dir)
    keys = sorted(series)
    k0 = {sk: eco.ev.algo_cf(series[sk]["values"], eco.K0_PARAMS)[3] for sk in keys}
    k1f = {sk: eco.k1.run(series[sk]["values"], series[sk]["ts"], **eco.cc.py_params(sk[1]))["flag"] for sk in keys}
    out = {}
    for name, fl in (("K0", k0), ("K1", k1f)):
        labels, flags, kinds, evs = eco.pool(keys, fl, series, events)
        out[name] = eco.ev.summarize(name, flags, labels, evs, 0, eco.cc.STEP_MIN)["point"]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=10)
    args = ap.parse_args()
    runs = []
    try:
        for i in range(args.seeds):
            seed, shift, d = 1000 + i, (i * 7) % 50, os.path.join("data_ci", f"s{i}")
            subprocess.run([sys.executable, "-I", os.path.join(HERE, "campus_sim.py"), "--out", d, "--seed", str(seed),
                            "--event-shift", str(shift), "--force"], check=True, capture_output=True)
            r = score(d)
            runs.append({"seed": seed, "event_shift": shift, **{k: {m: round(v[m], 4) for m in ("precision", "recall", "f1")} for k, v in r.items()}})
            print(f"tohum {seed} kaydırma {shift}: K0 F1 {r['K0']['f1']:.2f}  K1 F1 {r['K1']['f1']:.2f}", flush=True)
    finally:
        shutil.rmtree(os.path.join(HERE, "data_ci"), ignore_errors=True)
    lines = ["# Faz 3 — K0 ↔ K1 kampüs F1: çok tohumlu tekrar", "",
             f"- {len(runs)} bağımsız sentetik veri seti (tohum 1000..{999 + len(runs)}, olay zamanları 0–49 örnek kaydırılmış), "
             "her biri 12 seri; ölçüm evaluate_campus_offline.py ile aynı (\"tüm seriler\" havuzu, nokta bazında).",
             "- K1 ayarları bu veriler görülmeden seçildi. Aralık: ortalama ± t(0,975; n−1)·sd/√n.", "",
             "| Yöntem | Ölçüt | Ortalama | Std. sapma | %95 GA | En düşük | En yüksek |", "|---|---|---|---|---|---|---|"]
    summary = {}
    for k in ("K0", "K1"):
        for m in ("precision", "recall", "f1"):
            xs = [r[k][m] for r in runs]
            mean, sd, half = ci95(xs)
            summary[f"{k}_{m}"] = {"mean": round(mean, 4), "sd": round(sd, 4), "ci95": [round(mean - half, 4), round(mean + half, 4)]}
            lines.append(f"| {k} | {m} | {mean:.2f} | {sd:.2f} | [{mean - half:.2f}, {mean + half:.2f}] | {min(xs):.2f} | {max(xs):.2f} |")
    lines += ["", "| tohum | kaydırma | K0 F1 | K1 F1 |", "|---|---|---|---|"]
    lines += [f"| {r['seed']} | {r['event_shift']} | {r['K0']['f1']:.2f} | {r['K1']['f1']:.2f} |" for r in runs]
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    with open(os.path.join(HERE, "results", "seed-ci.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(HERE, "results", "seed-ci.json"), "w", encoding="utf-8") as fh:
        json.dump({"summary": summary, "runs": runs}, fh, indent=2)
    print("\n".join(lines))


if __name__ == "__main__":
    assert ci95([1.0, 1.0])[1] == 0.0
    main()
