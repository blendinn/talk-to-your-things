"""Faz 3 -- Kampüs verisinde K0 (kayan pencere z-skoru) ile K1 (Faz 2 düğümü) çevrimdışı karşılaştırma.

Her izlenen seri (cihaz, anahtar) ayrı işlenir; sonuçlar havuzlanıp tek tabloda ölçülür. İlk 61 örnek (10 saat)
her iki yöntem için ölçüm dışı. K1 ayarları campus_common.CAMPUS_OVERRIDES (veri görülmeden seçildi).

Kullanım:  python3 evaluate_campus_offline.py [--data data] [--data data_s2 ...] [--set key=harmonics ...]
Çıktı: results/campus-offline-<klasör>.md ve .json
"""
import argparse
import csv
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
FAZ2 = os.path.abspath(os.path.join(HERE, "..", "faz2"))
for p in (HERE, FAZ2, FAZ1):
    sys.path.insert(0, p)
import campus_common as cc  # noqa: E402
import evaluate as ev  # noqa: E402  (faz1/evaluate.py)
import k1_reference as k1  # noqa: E402

K0_PARAMS = {"window": 61, "short": 10, "z_threshold": 3.0, "min_count": 30, "std_floor": 0.05, "flat_std": 0.01}
SKIP = 61
PAD = 10
TYPES = ev.TYPES


def load(data_dir):
    path = os.path.join(HERE, data_dir)
    series = defaultdict(lambda: {"idx": [], "ts": [], "values": [], "labels": [], "kinds": []})
    with open(os.path.join(path, "samples.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["key"] not in cc.MONITORED:
                continue
            s = series[(r["device"], r["key"])]
            s["idx"].append(int(r["idx"]))
            s["ts"].append(int(r["ts_ms"]))
            s["values"].append(float(r["value"]))
            s["labels"].append(int(r["label"]))
            s["kinds"].append(r["type"])
    with open(os.path.join(path, "events.json"), encoding="utf-8") as fh:
        events = json.load(fh)["events"]
    return series, events


def pool(keys, flags_by_series, series, events):
    labels, flags, kinds, evs = [], [], [], []
    for sk in keys:
        s = series[sk]
        base = len(labels)
        labels += s["labels"][SKIP:]
        flags += flags_by_series[sk][SKIP:]
        kinds += s["kinds"][SKIP:]
        for e in events:
            if (e["device"], e["key"]) == sk:
                evs.append({**e, "start_idx": base + e["start_idx"] - SKIP, "end_idx": base + e["end_idx"] - SKIP})
        labels += [0] * PAD
        flags += [0] * PAD
        kinds += [""] * PAD
    return labels, flags, kinds, evs


def type_recall(flags, kinds):
    out = {}
    for t in TYPES:
        idx = [i for i, k in enumerate(kinds) if k == t]
        out[t] = [sum(flags[i] for i in idx), len(idx)]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", action="append", default=None)
    args = ap.parse_args()
    dirs = args.data or ["data", "data_s2"]
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)

    for d in dirs:
        if not os.path.exists(os.path.join(HERE, d, "samples.csv")):
            print(f"{d}: veri yok, atlandı")
            continue
        series, events = load(d)
        keys = sorted(series)
        k0 = {sk: ev.algo_cf(series[sk]["values"], K0_PARAMS)[3] for sk in keys}
        k1f = {sk: k1.run(series[sk]["values"], series[sk]["ts"], **cc.py_params(sk[1]))["flag"] for sk in keys}

        lines = [f"# Faz 3 — Kampüs verisi ({d}): K0 ↔ K1 çevrimdışı ölçüm", "",
                 f"- {len(keys)} izlenen seri, {len(events)} anomali olayı, örnek aralığı {cc.STEP_MIN} dk, ilk {SKIP} örnek ölçüm dışı.",
                 f"- K1 ayarları: {cc.CAMPUS_OVERRIDES} (veri görülmeden seçildi); donma eşiği: " +
                 ", ".join(f"{k}={v['flatStd']}" for k, v in cc.MONITORED.items()) + ".", ""]
        report = {}
        groups = [("tüm seriler", keys)] + [(f"yalnızca {key}", [sk for sk in keys if sk[1] == key]) for key in cc.MONITORED]
        for gname, gkeys in groups:
            rows, res = [], []
            for name, fl in (("K0 (z-skoru)", k0), ("K1 (düğüm)", k1f)):
                labels, flags, kinds, evs = pool(gkeys, fl, series, events)
                r = ev.summarize(name, flags, labels, evs, 0, cc.STEP_MIN)
                r["type_point_recall"] = type_recall(flags, kinds)
                res.append(r)
            lines += [f"## {gname}", "", ev.HEADER] + [ev.row(r) for r in res] + ["",
                      "Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):", "",
                      "| Yöntem | " + " | ".join(TYPES) + " |", "|---|" + "---|" * len(TYPES)]
            for r in res:
                cells = [f"{a}/{b}" + (f" ({100.0 * a / b:.0f}%)" if b else "") for a, b in (r["type_point_recall"][t] for t in TYPES)]
                lines.append(f"| {r['name']} | " + " | ".join(cells) + " |")
            lines.append("")
            report[gname] = res

        lines += ["## Olay bazında (tespit gecikmesi dk, '-' = kaçırıldı)", "",
                  "| # | cihaz | anahtar | tür | büyüklük | süre (örnek) | K0 | K1 |", "|---|---|---|---|---|---|---|---|"]
        for e in events:
            sk = (e["device"], e["key"])
            row = []
            for fl in (k0, k1f):
                hit = next((i for i in range(e["start_idx"], min(e["end_idx"] + ev.TOL, cc.N)) if fl[sk][i]), None)
                row.append("-" if hit is None else str((hit - e["start_idx"]) * cc.STEP_MIN))
            lines.append(f"| {e['id']} | {e['device']} | {e['key']} | {e['type']} | {e['magnitude']} | {e['end_idx'] - e['start_idx']} | {row[0]} | {row[1]} |")
        lines.append("")
        name = f"campus-offline-{d}"
        with open(os.path.join(HERE, "results", name + ".md"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        with open(os.path.join(HERE, "results", name + ".json"), "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2, ensure_ascii=False)
        print("\n".join(lines))


if __name__ == "__main__":
    main()
