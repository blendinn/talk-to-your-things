"""Faz 3 -- K1'in kampüs verisindeki yanlış alarmlarının nerede/ne zaman olduğunu ve ayar değişkenlerinin etkisini gösterir.

Yalnızca geliştirme veri seti (data) üzerinde çalıştırılmak üzere tasarlandı; held-out veri setine (data_s2) ayar
seçimi için BAKILMAZ.

Kullanım:  python3 analyze_campus_fp.py [--data data] [--harmonics 3 4 6]
"""
import argparse
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import evaluate_campus_offline as eco  # noqa: E402

ev, k1, cc = eco.ev, eco.k1, eco.cc
TOL = ev.TOL


def episodes(flags, events_for_series, n):
    near = [False] * n
    for e in events_for_series:
        for i in range(e["start_idx"], min(e["end_idx"] + TOL, n)):
            near[i] = True
    out, cur = [], None
    for i in range(eco.SKIP, n):
        if flags[i] and not near[i]:
            if cur and i - cur["last"] <= 3:
                cur["last"] = i
            else:
                cur = {"start": i, "last": i}
                out.append(cur)
    return out


def summarize_variant(series, events, keys, flags_by_series):
    labels, flags, kinds, evs = eco.pool(keys, flags_by_series, series, events)
    return ev.summarize("v", flags, labels, evs, 0, cc.STEP_MIN)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--harmonics", type=int, nargs="*", default=[3, 4, 6])
    ap.add_argument("--hat", action="store_true", help="hat tabanı (24 düğüm, ısınma 144) için yanlış alarmları göster")
    args = ap.parse_args()
    series, events = eco.load(args.data)
    keys = sorted(series)
    extra = {"seasonalBasis": "hat", "hatKnots": 24, "warmupSamples": 144} if args.hat else {}

    print(f"== {args.data}: K1 ({'hat 24 düğüm, ısınma 144' if args.hat else 'varsayılan kampüs ayarı, harmonics=3'}) yanlış alarm olayları")
    flags = {sk: k1.run(series[sk]["values"], series[sk]["ts"], **cc.py_params(sk[1], **extra))["flag"] for sk in keys}
    by_day, by_hour, rows = Counter(), Counter(), []
    for sk in keys:
        evs = [e for e in events if (e["device"], e["key"]) == sk]
        for ep in episodes(flags[sk], evs, cc.N):
            ts = series[sk]["ts"][ep["start"]]
            hour = int(((ts / 3600000.0) + cc.LOCAL_UTC_OFFSET_H) % 24)
            by_day[ep["start"] // 144] += 1
            by_hour[hour] += 1
            rows.append((sk, ep["start"], ep["last"] - ep["start"] + 1, hour))
    print("toplam:", len(rows), "| gün bazında (0=ilk gün):", dict(sorted(by_day.items())))
    print("yerel saat bazında:", dict(sorted(by_hour.items())))
    print("örnek (seri, başlangıç idx, uzunluk, yerel saat):", rows[:12])
    print("uzun yanlış alarmlar (>=12 örnek):", [(sk[0].replace('campus-', ''), sk[1], s, ln) for sk, s, ln, h in rows if ln >= 12])
    if args.hat:
        return

    print("\n== Harmonik sayısı taraması (yalnızca bu geliştirme veri setinde)")
    print(f"{'harmonics':>9} | olay | kesinlik | duyarlılık |   F1 | yanlış alarm olayı")
    for h in args.harmonics:
        fl = {sk: k1.run(series[sk]["values"], series[sk]["ts"], **cc.py_params(sk[1], harmonics=h))["flag"] for sk in keys}
        r = summarize_variant(series, events, keys, fl)
        p, e = r["point"], r["event"]
        print(f"{h:>9} | {e['detected']}/{e['total']:<2} | {p['precision']:>8.2f} | {p['recall']:>10.2f} | {p['f1']:.2f} | {e['false_episodes']}")


if __name__ == "__main__":
    main()
