"""Faz 2 -- K1'in yanlış alarm olaylarını ve kaçırdığı olayları listeler (neden analizi için).

Kullanım:  python3 analyze_fp.py
Çıktı: results/yanlis-alarm-analizi.md
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compare_offline as co  # noqa: E402

ev, k1 = co.ev, co.k1
TOL = ev.TOL


def episodes(flags, rules, events, n, lo):
    near = [False] * n
    for e in events:
        for i in range(e["start_idx"], min(e["end_idx"] + TOL, n)):
            near[i] = True
    out, cur = [], None
    for i in range(lo, n):
        if flags[i] and not near[i]:
            if cur and i - cur["last"] <= 3:
                cur["last"] = i
                cur["rules"] |= rules[i]
            else:
                cur = {"start": i, "last": i, "rules": rules[i]}
                out.append(cur)
    return out


def rule_names(mask):
    names = [(1, "nokta"), (2, "seri"), (4, "cusum"), (8, "donma")]
    return "+".join(n for b, n in names if mask & b) or "-"


def main():
    lines = ["# Faz 2 — K1 yanlış alarm ve kaçırılan olay analizi (çevrimdışı, varsayılan parametreler)", ""]
    for dname, path in co.DATASETS:
        if not os.path.exists(os.path.join(path, "dataset.csv")):
            continue
        d = co.load(path)
        n = len(d["values"])
        variants = [("K1", {})]
        if dname.startswith("C"):
            variants.append(("K1 (2 harmonik)", {"harmonics": 2}))
        for vname, ov in variants:
            out = k1.run(d["values"], d["ts"], **ov)
            eps = episodes(out["flag"], out["rule"], d["events"], n, 61)
            first_day = sum(1 for e in eps if e["start"] < 1440)
            lines += [f"## {dname} — {vname}", "",
                      f"- Yanlış alarm olayı: {len(eps)} (ilk 1440 örnekte: {first_day}, sonrasında: {len(eps) - first_day}).", ""]
            if eps:
                lines += ["| başlangıç idx | uzunluk | tetikleyen kural(lar) |", "|---|---|---|"]
                for e in eps:
                    lines.append(f"| {e['start']} | {e['last'] - e['start'] + 1} | {rule_names(e['rules'])} |")
                lines.append("")
            missed = []
            for e in d["events"]:
                hit = any(out["flag"][i] for i in range(e["start_idx"], min(e["end_idx"] + TOL, n)))
                if not hit:
                    missed.append(f"#{e['id']} {e['type']} (idx {e['start_idx']}, {e['end_idx'] - e['start_idx']} örnek)")
            lines += ["- Kaçırılan olaylar: " + (", ".join(missed) if missed else "yok"), ""]
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    with open(os.path.join(HERE, "results", "yanlis-alarm-analizi.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
