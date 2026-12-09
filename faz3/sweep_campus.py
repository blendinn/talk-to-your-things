"""Faz 3 -- Geliştirme veri setinde (data) mevsimsel taban seçeneklerini karşılaştırır.

Held-out veri setine (data_s2) BAKMADAN, yalnızca geliştirme verisinde ayar seçmek için kullanılır. Denenen her ayar
ve sonucu NOTLAR'a işlenir.

Kullanım:  python3 sweep_campus.py [--data data]
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import evaluate_campus_offline as eco  # noqa: E402

ev, k1, cc = eco.ev, eco.k1, eco.cc

VARIANTS = [
    ("K1 harmonik, H=3 (önceden seçilen)", {}),
    ("K1 hat, 24 düğüm, ısınma 144", {"seasonalBasis": "hat", "hatKnots": 24, "warmupSamples": 144}),
    ("K1 hat, 24 düğüm, ısınma 36", {"seasonalBasis": "hat", "hatKnots": 24, "warmupSamples": 36}),
    ("K1 hat, 48 düğüm, ısınma 144", {"seasonalBasis": "hat", "hatKnots": 48, "warmupSamples": 144}),
    # 2. tur: günden güne yük değişimine (sim'de %4) uyum için unutma çarpanı ve artık ağırlığı
    ("K1 hat 24/144, lambda 0.99", {"seasonalBasis": "hat", "hatKnots": 24, "warmupSamples": 144, "forgettingFactor": 0.99}),
    ("K1 hat 24/144, lambda 0.98", {"seasonalBasis": "hat", "hatKnots": 24, "warmupSamples": 144, "forgettingFactor": 0.98}),
    ("K1 hat 24/144, alpha 0.05", {"seasonalBasis": "hat", "hatKnots": 24, "warmupSamples": 144, "residualAlpha": 0.05}),
    ("K1 hat 24/144, lambda 0.99, alpha 0.05", {"seasonalBasis": "hat", "hatKnots": 24, "warmupSamples": 144, "forgettingFactor": 0.99, "residualAlpha": 0.05}),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    args = ap.parse_args()
    series, events = eco.load(args.data)
    keys = sorted(series)
    rows = []
    k0 = {sk: ev.algo_cf(series[sk]["values"], eco.K0_PARAMS)[3] for sk in keys}
    rows.append(("K0 (z-skoru)", k0))
    for name, extra in VARIANTS:
        fl = {sk: k1.run(series[sk]["values"], series[sk]["ts"], **cc.py_params(sk[1], **extra))["flag"] for sk in keys}
        rows.append((name, fl))
    print(f"Veri: {args.data}, {len(keys)} seri, {len(events)} olay (ilk {eco.SKIP} örnek ölçüm dışı)")
    print(f"{'yöntem':<38} | olay  | kesinlik | duyarlılık |   F1 | yanlış alarm olayı (günlük)")
    for name, fl in rows:
        labels, flags, kinds, evs = eco.pool(keys, fl, series, events)
        r = ev.summarize(name, flags, labels, evs, 0, cc.STEP_MIN)
        p, e = r["point"], r["event"]
        print(f"{name:<38} | {e['detected']}/{e['total']:<3} | {p['precision']:>8.2f} | {p['recall']:>10.2f} | {p['f1']:.2f} | {e['false_episodes']} ({e['false_episodes_per_day']:.2f})")


if __name__ == "__main__":
    main()
