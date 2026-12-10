"""Faz 4 -- results/runs.jsonl dosyasından okunabilir tablolar ve grafik üretir.

Kullanım (Windows ya da WSL, yalnızca standart kütüphane; matplotlib varsa grafik de çizer):
  python report.py --label ana --title "Deney 1: yol x hız" --out results/e1-tablo.md [--png results/e1-grafik.png]
"""
import argparse
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PATH_NAMES = {"min": "min (yalnızca kaydet)", "root": "root (kök zincir)", "k1": "k1 (K1 düğümü)", "cf": "cf (K0 calculated field)"}


def load(path, label):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("label") == label:
                rows.append(r)
    return rows


def f(v, nd=0, suffix=""):
    if v is None:
        return "-"
    return f"{v:.{nd}f}{suffix}"


def pct(v):
    return "-" if v is None else f"{100 * v:.1f}%"


def sustainable(r):
    """Hız 'kaldırıldı' sayılır: ham ve türetilmiş kayıt >= %99, medyan gecikme <= 1 sn, birikim <= 10 sn."""
    fin = r["keys"][r["final_key"]]
    raw = r["keys"]["temperature"]
    p50 = fin["latency_ms"].get("p50")
    if p50 is None or (fin["ws_ratio"] or 0) < 0.5:
        return None                          # WS oturumu kapandı: gecikme ölçülemedi
    return ((raw["rest_ratio"] or 0) >= 0.99 and (fin["rest_ratio"] or 0) >= 0.99
            and p50 <= 1000 and (fin["drain_s"] if fin["drain_s"] is not None else 99) <= 10)


def lat_cell(v, ws_ratio):
    txt = f(v)
    return txt if (ws_ratio or 0) >= 0.9 or txt == "-" else f"({txt})"


def table(rows):
    out = ["| yol | cihaz | hedef ileti/sn | cihaz başına | ham kayıt | türev kayıt | ham p50 / p99 (ms) | türev p50 / p95 / p99 (ms) | WS ham / türev | birikim (sn) | TB çekirdek | diğer çekirdek | üreteç çekirdek | CPU-ms/ileti | dışlanan | kaldırdı |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:--:|"]
    for r in rows:
        fk = r["final_key"]
        raw, fin = r["keys"]["temperature"], r["keys"][fk]
        derived = fk != "temperature"
        cpu_ms = 1000 * r["cpu"]["tb_cores"] / r["rate_target"]
        out.append("| {p} | {dev} | {rate} | {pd} | {rr} | {fr} | {r50} / {r99} | {d50} / {d95} / {d99} | {wr} / {wf} | {dr} | {tb} | {pg} | {gen}{lim} | {cm} | {ex} | {ok} |".format(
            p=PATH_NAMES.get(r["path"], r["path"]), dev=r["devices"], rate=r["rate_target"], pd=r["per_device_rate"],
            rr=pct(raw["rest_ratio"]), fr=pct(fin["rest_ratio"]) if derived else "–",
            r50=lat_cell(raw["latency_ms"].get("p50"), raw["ws_ratio"]), r99=lat_cell(raw["latency_ms"].get("p99"), raw["ws_ratio"]),
            d50=lat_cell(fin["latency_ms"].get("p50"), fin["ws_ratio"]) if derived else "–", d95=lat_cell(fin["latency_ms"].get("p95"), fin["ws_ratio"]) if derived else "–",
            d99=lat_cell(fin["latency_ms"].get("p99"), fin["ws_ratio"]) if derived else "–",
            wr=pct(raw["ws_ratio"]), wf=pct(fin["ws_ratio"]) if derived else "–", dr=f(fin["drain_s"], 1),
            tb=f(r["cpu"]["tb_cores"], 2), pg=f(r["cpu"].get("other_cores"), 2), gen=f(r["cpu"]["generator_cores"], 2),
            lim=" ⚠" if r.get("generator_limited") else "", cm=f(cpu_ms, 2), ex=sum(v.get("excluded_by_clock_step", 0) for v in r["keys"].values()), ok={True: "✓", False: "✗", None: "?"}[sustainable(r)]))
    return "\n".join(out)


def capacity(rows):
    by = {}
    for r in rows:
        by.setdefault(r["path"], []).append(r)
    out = ["| yol | kaldırdığı en yüksek hız (ileti/sn) | ilk kaldıramadığı hız | not |", "|---|---:|---:|---|"]
    for p in ("min", "root", "k1", "cf"):
        if p not in by:
            continue
        rs = sorted(by[p], key=lambda r: r["rate_target"])
        best, first_bad, note = None, None, ""
        for r in rs:
            ok = sustainable(r)
            if ok is None:
                note = (note + "; " if note else "") + f"{r['rate_target']}/sn: WS kapandı, gecikme ölçülemedi (kayıt {pct(r['keys'][r['final_key']]['rest_ratio'])})"
            elif ok:
                if first_bad is None:
                    best = r["rate_target"]
            elif first_bad is None:
                first_bad = r["rate_target"]
        if first_bad is None:
            note = ("denenen en yüksek hıza kadar kaldırdı" if not note else note)
            if rs and rs[-1].get("generator_limited"):
                note += " (üreteç sınırlı olabilir)"
        out.append(f"| {PATH_NAMES[p]} | {best if best is not None else '-'} | {first_bad if first_bad is not None else '-'} | {note} |")
    return "\n".join(out)


def marginal_cpu(rows):
    """Kaldırılan hızlarda (>=100/sn) TB çekirdek ~ a + b*hız doğrusal uyumu; b = ileti başına marjinal CPU (ms)."""
    out = ["| yol | taban CPU (çekirdek, hız=0'a ekstrapolasyon) | marjinal CPU (ms/ileti) | kullanılan hızlar |", "|---|---:|---:|---|"]
    for p in ("min", "root", "k1", "cf"):
        pts = [(r["rate_target"], r["cpu"]["tb_cores"]) for r in rows
               if r["path"] == p and r["rate_target"] >= 100 and sustainable(r) is not False and not r["keys"]["temperature"]["ws_ratio"] < 0.5]
        if len(pts) < 3:
            continue
        n = len(pts)
        mx, my = sum(x for x, _ in pts) / n, sum(y for _, y in pts) / n
        b = sum((x - mx) * (y - my) for x, y in pts) / sum((x - mx) ** 2 for x, _ in pts)
        a = my - b * mx
        out.append(f"| {PATH_NAMES[p]} | {a:.2f} | {1000 * b:.3f} | {min(x for x, _ in pts)}–{max(x for x, _ in pts)} ({n} nokta) |")
    return "\n".join(out)


def plot(rows, png):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib yok, grafik atlandı")
        return
    colors = {"min": "#2e7d32", "root": "#1976d2", "k1": "#e53935", "cf": "#6a1b9a"}
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.6))
    for p in ("min", "root", "k1", "cf"):
        rs = sorted([r for r in rows if r["path"] == p], key=lambda r: r["rate_target"])
        if not rs:
            continue
        x = [r["rate_target"] for r in rs]
        fin = [r["keys"][r["final_key"]]["latency_ms"].get("p50") for r in rs]
        p99 = [r["keys"][r["final_key"]]["latency_ms"].get("p95") for r in rs]
        axes[0].plot(x, fin, "o-", color=colors[p], label=PATH_NAMES[p])
        axes[0].plot(x, p99, "--", color=colors[p], alpha=0.5)
        axes[1].plot(x, [100 * (r["keys"][r["final_key"]]["rest_ratio"] or 0) for r in rs], "o-", color=colors[p], label=PATH_NAMES[p])
        axes[2].plot(x, [r["cpu"]["tb_cores"] for r in rs], "o-", color=colors[p], label=PATH_NAMES[p])
    axes[0].set_title("Uçtan uca gecikme (düz: p50, kesik: p95)\nson anahtar (k1_zscore / zscore / temperature)")
    axes[0].set_ylabel("ms"); axes[0].set_yscale("log")
    axes[1].set_title("Türetilmiş çıktının kaydedilme oranı"); axes[1].set_ylabel("% (gönderilen iletiye göre)"); axes[1].set_ylim(0, 105)
    axes[2].set_title("taban platform JVM işlemci kullanımı"); axes[2].set_ylabel("çekirdek")
    for ax in axes:
        ax.set_xscale("log"); ax.set_xlabel("hedef ileti/sn (20 cihaz)"); ax.grid(alpha=0.3)
    axes[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(png, dpi=130)
    print("grafik:", png)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default=os.path.join(HERE, "results", "runs.jsonl"))
    ap.add_argument("--label", default="ana")
    ap.add_argument("--title", default="")
    ap.add_argument("--out", default=None)
    ap.add_argument("--png", default=None)
    ap.add_argument("--brief", action="store_true", help="kaldırılan hız ve marjinal CPU bölümlerini atla")
    args = ap.parse_args()
    rows = load(args.runs, args.label)
    order = {"min": 0, "root": 1, "k1": 2, "cf": 3}
    rows.sort(key=lambda r: (order.get(r["path"], 9), r["rate_target"], r["devices"]))
    text = f"## {args.title or args.label}\n\n### Koşular\n\n{table(rows)}\n"
    if not args.brief:
        text += f"\n### Kaldırılan hız\n\n{capacity(rows)}\n\n### Marjinal CPU maliyeti\n\n{marginal_cpu(rows)}\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("yazıldı:", args.out)
    else:
        print(text)
    if args.png:
        plot(rows, args.png)


if __name__ == "__main__":
    main()
