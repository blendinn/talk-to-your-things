"""Faz 2 -- Platformda çalışan K1 düğümünün uçtan uca (E2E) ölçümü.

Her veri seti için:
  * Tamlık: her mesaj için k1_* çıktısı üretildi mi? (Faz 1'de K0 CF'si canlı akışta çıktı kaybediyordu.)
  * Parite: platform çıktısı ↔ Python referansı (k1_reference.py), aynı veride.
  * Başarı: nokta ve olay bazlı metrikler; K0 ile yan yana (A için K0 platform CF çıktısı, B için çevrimdışı K0).

Kullanım (WSL):  bash ../faz1/wsl-run.sh evaluate_k1_platform.py
Çıktı: results/e2e-platform<ek>.md ve .json   (ek: --suffix, ör. -43; eski sonuç dosyalarının üzerine yazılmaz)
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, HERE)
import compare_offline as co  # noqa: E402  (load, evaluate_region, ev, k1, K0_PARAMS, TYPES)
from ttyt_client import TB, load_env  # noqa: E402

ev, k1, TYPES = co.ev, co.k1, co.TYPES
TARGETS = [("A (tasarım)", "data", "anomaly-sensor-k1-a"), ("B (held-out)", "data_b", "anomaly-sensor-k1-b")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suffix", default="", help="çıktı dosya adı eki (ör. -43)")
    ap.add_argument("--platform-label", default="", help="başlığa yazılacak platform sürümü")
    args = ap.parse_args()
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids_k1.json"), encoding="utf-8") as fh:
        k1_ids = json.load(fh)["devices"]
    with open(os.path.join(FAZ1, "data", "ids.json"), encoding="utf-8") as fh:
        k0_dev = json.load(fh)["device_id"]

    lines = ["# Faz 2 — Platformda K1 düğümü: uçtan uca ölçüm" + (f" ({args.platform_label})" if args.platform_label else ""), "",
             "Düğüm: `anomaly detection` (Java, ANALYTICS), varsayılan parametreler. Zincir: `K1 anomaly chain`. "
             "Her veri seti kendi cihazına, Faz 1'deki gibi ~20 mesaj/sn ile, örnek başına bir mesaj olarak gönderildi.", ""]
    report = {}
    for dname, data_dir, k1_name in TARGETS:
        d = co.load(os.path.join(FAZ1, data_dir))
        n, ts = len(d["values"]), d["ts"]
        dev = k1_ids[k1_name]["id"]
        series = ev.fetch_series(tb, dev, ["temperature", "k1_zscore", "k1_anomaly", "k1_rule"], ts[0], ts[-1])
        raw = sum(1 for t in ts if t in series["temperature"])
        got = [i for i in range(n) if ts[i] in series["k1_zscore"]]
        flags = [int(series["k1_anomaly"].get(ts[i], 0)) for i in range(n)]
        rules = [int(series["k1_rule"].get(ts[i], 0)) for i in range(n)]
        z = [float(series["k1_zscore"].get(ts[i], 0.0)) for i in range(n)]
        ref = k1.run(d["values"], ts)
        max_dz = max((abs(z[i] - ref["z"][i]) for i in got), default=float("nan"))
        flag_diff = sum(1 for i in got if flags[i] != ref["flag"][i])
        rule_diff = sum(1 for i in got if rules[i] != ref["rule"][i])
        first = next((i for i in got if flags[i] != ref["flag"][i]), None)

        lines += [f"## Veri seti {dname} — cihaz `{k1_name}`", "",
                  f"- **Tamlık:** ham telemetri {raw}/{n}; K1 çıktısı {len(got)}/{n}.",
                  f"- **Parite (platform ↔ Python):** en büyük |Δz| = {max_dz:.2e}; `anomaly` bayrağı farklı örnek: {flag_diff}; "
                  f"`rule` farklı örnek: {rule_diff}" + (f" (ilk fark indeksi {first})" if first is not None else "") + ".", ""]

        if data_dir == "data":
            s0 = ev.fetch_series(tb, k0_dev, ["anomaly"], ts[0], ts[-1])
            k0_flags = [int(s0["anomaly"].get(ts[i], 0)) for i in range(n)]
            k0_name = "K0 (platform CF, yeniden işlenmiş)"
        else:
            k0_flags = ev.algo_cf(d["values"], co.K0_PARAMS)[3]
            k0_name = "K0 (z-skoru, çevrimdışı)"
        runs = [(k0_name, k0_flags), ("K1 (platform düğümü)", flags)]
        report[dname] = {"completeness": [len(got), n], "parity": {"max_dz": max_dz, "flag_diff": flag_diff, "rule_diff": rule_diff}}
        for rname, lo in (("tüm seri (indeks ≥ 61)", 61), ("ilk günden sonra (indeks ≥ 1440)", 1440)):
            res = [co.evaluate_region(name, f, d, lo) for name, f in runs]
            lines += [f"### {rname}", "", ev.HEADER] + [ev.row(r) for r in res] + ["",
                      "Tür bazında nokta duyarlılığı (işaretlenen / etiketli örnek):", "",
                      "| Yöntem | " + " | ".join(TYPES) + " |", "|---|" + "---|" * len(TYPES)]
            for r in res:
                cells = [f"{a}/{b}" + (f" ({100.0 * a / b:.0f}%)" if b else "") for a, b in (r["type_point_recall"][t] for t in TYPES)]
                lines.append(f"| {r['name']} | " + " | ".join(cells) + " |")
            lines.append("")
            report[dname][rname] = res

    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    with open(os.path.join(HERE, "results", f"e2e-platform{args.suffix}.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(HERE, "results", f"e2e-platform{args.suffix}.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
