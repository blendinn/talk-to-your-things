"""Faz 2 -- Kademe 0 (z-skoru CF) ile Kademe 1 (RLS + CUSUM) çevrimdışı karşılaştırma.

Veri setleri:
  A: Faz 1'deki veri (tasarım sırasında görülen).
  B: held-out; farklı tohum, gürültü, genlik ve faz (algoritma ve parametreler B görülmeden sabitlendi).
  C: model uyumsuzluğu testi; mevsimsellik tek sinüs değil (ikinci harmonik eklendi). Algoritma tek
     harmonikle tasarlandı; C'de hem varsayılan (1 harmonik) hem 2 harmonik ayarı ölçülür.
Aynı ölçüm fonksiyonları (faz1/evaluate.py) kullanılır.

Kullanım:  python3 compare_offline.py [--set anahtar=değer ...]     (K1 parametrelerini geçici değiştirir)
Çıktı:  results/karsilastirma-cevrimdisi.md ve .json
"""
import argparse
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, FAZ1)
sys.path.insert(0, HERE)
import evaluate as ev  # noqa: E402  (faz1/evaluate.py: algo_cf, summarize, row, HEADER)
import k1_reference as k1  # noqa: E402

K0_PARAMS = {"window": 61, "short": 10, "z_threshold": 3.0, "min_count": 30, "std_floor": 0.05, "flat_std": 0.01}
TYPES = ev.TYPES
INT_KEYS = ("warmup", "n_run", "n_calm", "flat_window", "max_flag_run", "harmonics")
DATASETS = [("A (tasarım)", os.path.join(FAZ1, "data")),
            ("B (held-out)", os.path.join(FAZ1, "data_b")),
            ("C (model uyumsuzluğu)", os.path.join(FAZ1, "data_c"))]
EXTRA_VARIANTS = {"C (model uyumsuzluğu)": [("K1 (2 harmonik)", {"harmonics": 2})]}


def load(path):
    with open(os.path.join(path, "dataset.csv"), encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    with open(os.path.join(path, "events.json"), encoding="utf-8") as fh:
        meta = json.load(fh)
    return {
        "values": [float(r["temperature"]) for r in rows], "ts": [int(r["ts_ms"]) for r in rows],
        "labels": [int(r["label"]) for r in rows], "kinds": [r["type"] for r in rows],
        "events": meta["events"], "step_min": meta["step_s"] / 60.0, "meta": meta,
    }


def per_type_recall(flags, kinds, lo):
    out = {}
    for t in TYPES:
        idx = [i for i in range(lo, len(kinds)) if kinds[i] == t]
        out[t] = [sum(flags[i] for i in idx), len(idx)]
    return out


def evaluate_region(name, flags, d, lo):
    events = [e for e in d["events"] if e["start_idx"] >= lo]
    r = ev.summarize(name, flags, d["labels"], events, lo, d["step_min"])
    r["type_point_recall"] = per_type_recall(flags, d["kinds"], lo)
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", action="append", default=[], help="K1 parametresi, örn. --set k_point=3.5")
    args = ap.parse_args()
    overrides = {}
    for item in args.set:
        key, value = item.split("=", 1)
        overrides[key] = int(value) if key in INT_KEYS else float(value)

    eff = dict(k1.DEFAULTS)
    eff.update(overrides)
    lines = ["# Faz 2 — Kademe 0 ↔ Kademe 1 çevrimdışı karşılaştırma", "",
             "K1 parametreleri: " + ", ".join(f"{k}={v}" for k, v in eff.items()), "",
             "K0: son 61 örnekte z-skoru (eşik 3) + donma kuralı (Faz 1'deki platform CF'sinin Python karşılığı).",
             "K1: harmonik regresyon (RLS) tabanlı artık + nokta/seri/CUSUM/donma kuralları (k1_reference.py).", ""]
    report = {"k1_params": eff, "datasets": {}}

    for dname, path in DATASETS:
        if not os.path.exists(os.path.join(path, "dataset.csv")):
            lines += [f"## Veri seti {dname}: dosya yok, atlandı.", ""]
            continue
        d = load(path)
        n = len(d["values"])
        m = d["meta"]
        lines += [f"## Veri seti {dname}", "",
                  f"- {n} örnek, {len(d['events'])} olay, {sum(d['labels'])} etiketli örnek; seed={m.get('seed')}, "
                  f"gürültü={m.get('noise', 0.3)}, genlik={m.get('amp', 4.0)}, faz={m.get('phase_h', 8.0)} sa, "
                  f"2. harmonik={m.get('h2', 0.0)}.", ""]
        runs = [("K0 (z-skoru CF)", ev.algo_cf(d["values"], K0_PARAMS)[3]),
                ("K1 (RLS + CUSUM)", k1.run(d["values"], d["ts"], **overrides)["flag"])]
        for label, extra in EXTRA_VARIANTS.get(dname, []):
            ov = dict(overrides)
            ov.update(extra)
            runs.append((label, k1.run(d["values"], d["ts"], **ov)["flag"]))
        report["datasets"][dname] = {}
        for rname, lo in (("tüm seri (indeks ≥ 61)", 61), ("ilk günden sonra (indeks ≥ 1440)", 1440)):
            res = [evaluate_region(name, flags, d, lo) for name, flags in runs]
            lines += [f"### {rname}", "", ev.HEADER] + [ev.row(r) for r in res] + [
                "", "Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):", "",
                "| Yöntem | " + " | ".join(TYPES) + " |", "|---|" + "---|" * len(TYPES)]
            for r in res:
                cells = [f"{a}/{b}" + (f" ({100.0 * a / b:.0f}%)" if b else "") for a, b in (r["type_point_recall"][t] for t in TYPES)]
                lines.append(f"| {r['name']} | " + " | ".join(cells) + " |")
            lines.append("")
            report["datasets"][dname][rname] = res
        all_res = report["datasets"][dname]["tüm seri (indeks ≥ 61)"]
        names = [r["name"] for r in all_res]
        details = [{x["id"]: x for x in r["event"]["detail"]} for r in all_res]
        lines += ["### Olay bazında (tüm seri): tespit gecikmesi (dk), '-' = kaçırıldı", "",
                  "| # | tür | başlangıç idx | uzunluk | " + " | ".join(names) + " |", "|---|---|---|---|" + "---|" * len(names)]
        for x in all_res[0]["event"]["detail"]:
            cells = []
            for dd in details:
                v = dd[x["id"]]["delay_min"]
                cells.append("-" if v is None else str(int(v)))
            lines.append(f"| {x['id']} | {x['type']} | {x['start']} | {x['length']} | " + " | ".join(cells) + " |")
        lines.append("")

    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    with open(os.path.join(HERE, "results", "karsilastirma-cevrimdisi.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(HERE, "results", "karsilastirma-cevrimdisi.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
