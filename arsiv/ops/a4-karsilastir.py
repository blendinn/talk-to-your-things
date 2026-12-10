#!/usr/bin/env python3
"""A4 -- 4.4 ölçümleri ile 4.3 yeniden ölçümlerini yan yana tabloya döker.

Eski (4.4) sonuç dosyalarına dokunmaz (yalnızca okur).
- Faz 1, 2, 3 ve 5 için `*-43.md` dosyalarının sonuna "## 4.4 ↔ 4.3 yan yana" bölümünü ekler.
- Faz 4 için `faz4/results/runs-43.jsonl` ile 4.4 `faz4/results/runs.jsonl` (etiket `ana`) verilerinden
  `faz4/results/yuk-testi-ozet-43.md` özet ve yan yana karşılaştırma raporunu üretir.
Tekrar çalıştırılabilir (idempotent).

Kullanım:  python3 ops/a4-karsilastir.py [faz1|faz2|faz3|faz4|faz5 ...]   (varsayılan: hepsi)
"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "faz4"))
import report as faz4_report  # noqa: E402

MARK = "## 4.4 ↔ 4.3 yan yana"


def jload(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return json.load(fh)


def write_section(md_rel, body):
    path = os.path.join(ROOT, md_rel)
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    if MARK in text:
        text = text[:text.index(MARK)].rstrip() + "\n"
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text.rstrip() + "\n\n" + MARK + "\n\n" + body.rstrip() + "\n")
    print("yazıldı:", md_rel)


def fmt(v, nd=2):
    return "-" if v is None else f"{v:.{nd}f}"


def sci(v):
    return "-" if v is None else f"{v:.2e}"


def metric_rows(old_rows, new_rows):
    """old_rows/new_rows: summarize() çıktıları (name, point, event). Aynı sırada eşleşir."""
    out = [
        "| Yöntem | Kesinlik 4.4 | Kesinlik 4.3 | Duyarlılık 4.4 | Duyarlılık 4.3 | **F1 4.4** | **F1 4.3** | ΔF1 | Olay 4.4 | Olay 4.3 | Yanlış alarm olayı 4.4 | Yanlış alarm olayı 4.3 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for o, n in zip(old_rows, new_rows):
        po, pn, eo, en = o["point"], n["point"], o["event"], n["event"]
        out.append(
            f"| {n['name']} | {fmt(po['precision'])} | {fmt(pn['precision'])} | {fmt(po['recall'])} | {fmt(pn['recall'])} | "
            f"{fmt(po['f1'])} | {fmt(pn['f1'])} | {pn['f1'] - po['f1']:+.3f} | {eo['detected']}/{eo['total']} | {en['detected']}/{en['total']} | "
            f"{eo['false_episodes']} | {en['false_episodes']} |"
        )
    return out


def faz1():
    old, new = jload("faz1/results/faz1-sonuclar.json"), jload("faz1/results/faz1-sonuclar-43.json")
    po, pn = old["parity"], new["parity"]
    ok = (
        pn["got"] > 0
        and pn["max_abs_diff_z"] is not None
        and pn["max_abs_diff_z"] <= 1e-11
        and pn["anomaly_mismatch"] == 0
        and pn["flat_mismatch"] == 0
    )
    b = [
        "### Parite (platform CF çıktısı ↔ çevrimdışı Python)",
        "",
        "| Ölçüt | 4.4 (reprocess sonrası) | 4.3 (kapalı döngü canlı akış) | Eşik |",
        "|---|---:|---:|---|",
        f"| Platformda çıktısı olan örnek | {po['got']}/{old['n']} | {pn['got']}/{new['n']} | – |",
        f"| Eksik çıktı | {po['missing']} | {pn['missing']} | – |",
        f"| en büyük \\|Δz\\| (eşleşen örneklerde) | {sci(po['max_abs_diff_z'])} | {sci(pn['max_abs_diff_z'])} | ≤ 1e-11 |",
        f"| `anomaly` bayrağı farkı | {po['anomaly_mismatch']} | {pn['anomaly_mismatch']} | 0 |",
        f"| `flat` bayrağı farkı | {po['flat_mismatch']} | {pn['flat_mismatch']} | 0 |",
        f"| Alarm sayısı (ALARM CF) | {old['alarms']['total']} | {new['alarms']['total']} | – |",
        "",
        f"**Parite eşikleri (|Δz| ≤ 1e-11, bayrak farkı 0): {'SAĞLANDI' if ok else 'SAĞLANMADI'}** "
        f"(eşleşen {pn['got']}/{new['n']} örnek üzerinde).",
        "",
        "> Not (4.3 farkı): taban platform 4.3'te `/reprocessAndWait` ucu bulunmaz ve `TsRollingArgumentEntry` pencere "
        "süresini `System.currentTimeMillis() - timeWindow` ile keser (`setup_platform.py` içinde `timeWindow` geniş "
        "tutularak pencere boyutu `limit=61` ve `limit=10` ile sınırlandı; kapalı döngü yayınla eksiksiz çıktı alındı).",
        "",
        "### Başarı (F1 ve ilgili ölçütler; aynı veri, aynı ölçüm betiği)",
        "",
    ]
    b += metric_rows(old["results"], new["results"])
    write_section("faz1/results/faz1-sonuclar-43.md", "\n".join(b))


def faz2():
    old, new = jload("faz2/results/e2e-platform.json"), jload("faz2/results/e2e-platform-43.json")
    b = []
    for ds in new:
        o, n = old[ds], new[ds]
        ok = n["parity"]["max_dz"] <= 1e-11 and n["parity"]["flag_diff"] == 0 and n["parity"]["rule_diff"] == 0
        b += [
            f"### Veri seti {ds}",
            "",
            "| Ölçüt | 4.4 | 4.3 | Eşik |",
            "|---|---:|---:|---|",
            f"| K1 çıktısı (tamlık) | {o['completeness'][0]}/{o['completeness'][1]} | {n['completeness'][0]}/{n['completeness'][1]} | – |",
            f"| en büyük \\|Δz\\| | {sci(o['parity']['max_dz'])} | {sci(n['parity']['max_dz'])} | ≤ 1e-11 |",
            f"| `anomaly` bayrağı farkı | {o['parity']['flag_diff']} | {n['parity']['flag_diff']} | 0 |",
            f"| `rule` farkı | {o['parity']['rule_diff']} | {n['parity']['rule_diff']} | 0 |",
            "",
            f"**Parite eşikleri: {'SAĞLANDI' if ok else 'SAĞLANMADI'}**",
            "",
        ]
        for region in [k for k in n if k not in ("completeness", "parity")]:
            b += [f"#### {region}", ""] + metric_rows(o[region], n[region]) + [""]
    write_section("faz2/results/e2e-platform-43.md", "\n".join(b))


def faz3():
    new_s2 = jload("faz3/results/campus-e2e-43.json")
    data_dir = new_s2.get("data_dir", "data_s2")
    ok_s2 = new_s2["parity"]["max_dz"] <= 1e-11 and new_s2["parity"]["flag_diff"] == 0

    b = []
    if data_dir == "data_s2":
        old_s2_off = jload("faz3/results/campus-offline-data_s2.json")
        b += [
            "### A) Held-out veri seti `data_s2` (Görev A4 ana ölçümü: 4.3 platform E2E ↔ 4.4 S2 referans)",
            "",
            "> Not: 4.4'te `data_s2` yalnızca çevrimdışı referansla ölçülmüştü (`campus-offline-data_s2.md`; K1 düğümü 4.4'te "
            "`|Δz|=0` parite gösterdiği için 4.4 S2 F1 değerleri birebir aynıdır). 4.3'te `data_s2` doğrudan platform üzerinde "
            "12 cihaza uçtan uca koşuldu.",
            "",
            "| 4.3 Platform Ölçütü (`data_s2`) | Değer | Eşik |",
            "|---|---:|---|",
            f"| K1 çıktısı (tamlık) | {new_s2['completeness'][0]}/{new_s2['completeness'][1]} | 6912/6912 |",
            f"| en büyük \\|Δz\\| (platform ↔ Python) | {sci(new_s2['parity']['max_dz'])} | ≤ 1e-11 |",
            f"| `anomaly` bayrağı farkı | {new_s2['parity']['flag_diff']} | 0 |",
            f"| K1 bayrak öbeği ↔ alarmı olan öbek | {new_s2['alarms']['flag_runs']} ↔ {new_s2['alarms']['runs_with_alarm']} | eşit |",
            f"| Olayı kapsayan öbek için alarm | {new_s2['alarms']['events_covered_by_alarm'][0]}/{new_s2['alarms']['events_covered_by_alarm'][1]} | – |",
            f"| Alarm başlangıcı olay aralığında | {new_s2['alarms']['events_alarm_start_in_window'][0]}/{new_s2['alarms']['events_alarm_start_in_window'][1]} | – |",
            f"| Alarm sayısı (tür bazında) | {new_s2['alarms']['by_type']} | – |",
            f"| Bina gücü ↔ sayaç, en büyük göreli fark | {sci(new_s2['aggregation']['max_rel_building_vs_meter'])} | – |",
            f"| Kampüs gücü çıktı sayısı (4.3 canlı deduplication=10s) | {new_s2['aggregation']['campus_points']} | – |",
            f"| Kampüs gücü ↔ bina toplamı, en büyük mutlak fark (kW) | {sci(new_s2['aggregation']['campus_vs_sum_max_abs'])} | – |",
            "",
            f"**S2 Parite eşikleri (|Δz| ≤ 1e-11, bayrak farkı 0): {'SAĞLANDI' if ok_s2 else 'SAĞLANMADI'}**",
            "",
        ]
        for g in [k for k in new_s2 if k not in ("data_dir", "completeness", "parity", "alarms", "aggregation")]:
            b += [f"#### `data_s2` — {g}", ""] + metric_rows(old_s2_off[g], new_s2[g]) + [""]

        # Eğer S1 de 4.3 platformunda koşulduysa, 4.4 campus-e2e.json ile birebir aynı veri karşılaştırmasını da ekle
        s1_rel = "faz3/results/campus-e2e-s1-43.json"
        if os.path.exists(os.path.join(ROOT, s1_rel)):
            old_s1 = jload("faz3/results/campus-e2e.json")
            new_s1 = jload(s1_rel)
            ok_s1 = new_s1["parity"]["max_dz"] <= 1e-11 and new_s1["parity"]["flag_diff"] == 0
            b += [
                "### B) Geliştirme veri seti `data` (S1: 4.4 `campus-e2e.md` ile birebir aynı veri üzerinde platform ↔ platform)",
                "",
                "| Ölçüt (`data` / S1) | 4.4 | 4.3 | Eşik |",
                "|---|---:|---:|---|",
                f"| K1 çıktısı (tamlık) | {old_s1['completeness'][0]}/{old_s1['completeness'][1]} | {new_s1['completeness'][0]}/{new_s1['completeness'][1]} | – |",
                f"| en büyük \\|Δz\\| | {sci(old_s1['parity']['max_dz'])} | {sci(new_s1['parity']['max_dz'])} | ≤ 1e-11 |",
                f"| `anomaly` bayrağı farkı | {old_s1['parity']['flag_diff']} | {new_s1['parity']['flag_diff']} | 0 |",
                f"| K1 bayrak öbeği ↔ alarmı olan öbek | {old_s1['alarms']['flag_runs']} ↔ {old_s1['alarms']['runs_with_alarm']} | {new_s1['alarms']['flag_runs']} ↔ {new_s1['alarms']['runs_with_alarm']} | eşit |",
                f"| Olayı kapsayan öbek için alarm | {old_s1['alarms']['events_covered_by_alarm'][0]}/{old_s1['alarms']['events_covered_by_alarm'][1]} | {new_s1['alarms']['events_covered_by_alarm'][0]}/{new_s1['alarms']['events_covered_by_alarm'][1]} | – |",
                f"| Alarm sayısı (tür bazında) | {old_s1['alarms']['by_type']} | {new_s1['alarms']['by_type']} | – |",
                f"| Bina gücü ↔ sayaç, en büyük göreli fark | {sci(old_s1['aggregation']['max_rel_building_vs_meter'])} | {sci(new_s1['aggregation']['max_rel_building_vs_meter'])} | – |",
                f"| Kampüs gücü çıktı sayısı | {old_s1['aggregation']['campus_points']} (reprocess) | {new_s1['aggregation']['campus_points']} (canlı dedup=10s) | – |",
                f"| Kampüs gücü ↔ bina toplamı, en büyük mutlak fark (kW) | {sci(old_s1['aggregation']['campus_vs_sum_max_abs'])} | {sci(new_s1['aggregation']['campus_vs_sum_max_abs'])} | – |",
                "",
                f"**S1 Parite eşikleri: {'SAĞLANDI' if ok_s1 else 'SAĞLANMADI'}**",
                "",
            ]
            for g in [k for k in new_s1 if k not in ("data_dir", "completeness", "parity", "alarms", "aggregation")]:
                b += [f"#### `data` (S1) — {g}", ""] + metric_rows(old_s1[g], new_s1[g]) + [""]
    else:
        old = jload("faz3/results/campus-e2e.json")
        b += [
            "| Ölçüt | 4.4 | 4.3 | Eşik |",
            "|---|---:|---:|---|",
            f"| K1 çıktısı (tamlık) | {old['completeness'][0]}/{old['completeness'][1]} | {new_s2['completeness'][0]}/{new_s2['completeness'][1]} | – |",
            f"| en büyük \\|Δz\\| | {sci(old['parity']['max_dz'])} | {sci(new_s2['parity']['max_dz'])} | ≤ 1e-11 |",
            f"| `anomaly` bayrağı farkı | {old['parity']['flag_diff']} | {new_s2['parity']['flag_diff']} | 0 |",
            "",
            f"**Parite eşikleri: {'SAĞLANDI' if ok_s2 else 'SAĞLANMADI'}**",
            "",
        ]
        for g in [k for k in new_s2 if k not in ("data_dir", "completeness", "parity", "alarms", "aggregation")]:
            b += [f"### {g}", ""] + metric_rows(old[g], new_s2[g]) + [""]

    write_section("faz3/results/campus-e2e-43.md", "\n".join(b))


def _max_sustained(rows, path):
    rs = sorted([r for r in rows if r["path"] == path], key=lambda r: r["rate_target"])
    best, first_bad = None, None
    for r in rs:
        ok = faz4_report.sustainable(r)
        if ok is True and first_bad is None:
            best = r["rate_target"]
        elif ok is False and first_bad is None:
            first_bad = r["rate_target"]
    return best, first_bad


def _marg_cpu_val(rows, path):
    pts = [
        (r["rate_target"], r["cpu"]["tb_cores"])
        for r in rows
        if r["path"] == path
        and r["rate_target"] >= 100
        and faz4_report.sustainable(r) is not False
        and not (r["keys"]["temperature"]["ws_ratio"] or 0) < 0.5
    ]
    if len(pts) < 3:
        return None
    n = len(pts)
    mx = sum(x for x, _ in pts) / n
    my = sum(y for _, y in pts) / n
    den = sum((x - mx) ** 2 for x, _ in pts)
    return (1000.0 * sum((x - mx) * (y - my) for x, y in pts) / den) if den > 0 else None


def faz4():
    old_runs = faz4_report.load(os.path.join(ROOT, "faz4", "results", "runs.jsonl"), "ana")
    new_runs = faz4_report.load(os.path.join(ROOT, "faz4", "results", "runs-43.jsonl"), "ana-43")
    order = {"min": 0, "root": 1, "k1": 2, "cf": 3}
    old_runs.sort(key=lambda r: (order.get(r["path"], 9), r["rate_target"], r["devices"]))
    new_runs.sort(key=lambda r: (order.get(r["path"], 9), r["rate_target"], r["devices"]))

    total_sent = sum(r.get("sent_measured", 0) for r in new_runs)
    lines = [
        "# Faz 4 — Yük ve gecikme testi: özet (taban platform 4.3.1.9)",
        "",
        "Tek makine (WSL2, 16 mantıksal işlemci), **taban platform 4.3.1.9** (Apache 2.0, OpenJDK 17, heap `-Xmx1536M`), "
        "PostgreSQL aynı makinede, yük üreteci aynı makinede.",
        f"Görev A4 kapsamında 4 yolda tek hız merdiveni (20 cihaz, 5 sn ısınma + 30 sn ölçüm) koşuldu: "
        f"toplam **{len(new_runs)} koşu**, ölçülen **{total_sent:,}** ileti. Ham veri: `runs-43.jsonl`.",
        "",
        "## Deney 1 (4.3.1.9): dört yol × hız merdiveni (20 cihaz)",
        "",
        "### Koşular",
        "",
        faz4_report.table(new_runs),
        "",
        "### Kaldırılan hız (4.3.1.9)",
        "",
        faz4_report.capacity(new_runs),
        "",
        "### Marjinal CPU maliyeti (4.3.1.9)",
        "",
        faz4_report.marginal_cpu(new_runs),
        "",
        MARK,
        "",
        "### Yol bazında kapasite ve marjinal CPU karşılaştırması (20 cihaz)",
        "",
        "| Yol | Kaldırdığı en yüksek hız 4.4 (ileti/sn) | Kaldırdığı en yüksek hız 4.3 (ileti/sn) | İlk doyma hızı 4.4 | İlk doyma hızı 4.3 | Marjinal CPU 4.4 (ms/ileti) | Marjinal CPU 4.3 (ms/ileti) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for p in ("min", "root", "k1", "cf"):
        b44, f44 = _max_sustained(old_runs, p)
        b43, f43 = _max_sustained(new_runs, p)
        c44, c43 = _marg_cpu_val(old_runs, p), _marg_cpu_val(new_runs, p)
        lines.append(
            f"| {faz4_report.PATH_NAMES[p]} | {b44 if b44 is not None else '-'} | {b43 if b43 is not None else '-'} | "
            f"{f44 if f44 is not None else '-'} | {f43 if f43 is not None else '-'} | "
            f"{fmt(c44, 3)} | {fmt(c43, 3)} |"
        )

    lines += [
        "",
        "### Hız basamağı bazında 4.4 ↔ 4.3 yan yana (20 cihaz, son anahtar)",
        "",
        "| Yol | Hedef (ileti/sn) | Son anahtar kayıt 4.4 | Son anahtar kayıt 4.3 | Son p50 gecikme 4.4 (ms) | Son p50 gecikme 4.3 (ms) | TB çekirdek 4.4 | TB çekirdek 4.3 | Kaldırdı 4.4 | Kaldırdı 4.3 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|:--:|:--:|",
    ]
    old_map = {(r["path"], r["rate_target"]): r for r in old_runs}
    new_map = {(r["path"], r["rate_target"]): r for r in new_runs}
    all_keys = sorted(set(old_map) | set(new_map), key=lambda x: (order.get(x[0], 9), x[1]))
    ok_sym = {True: "✓", False: "✗", None: "?"}
    for key in all_keys:
        p, rate = key
        ro, rn = old_map.get(key), new_map.get(key)
        def cell_rec(r):
            if not r:
                return "–"
            return faz4_report.pct(r["keys"][r["final_key"]]["rest_ratio"])
        def cell_p50(r):
            if not r:
                return "–"
            fin = r["keys"][r["final_key"]]
            return faz4_report.lat_cell(fin["latency_ms"].get("p50"), fin["ws_ratio"])
        def cell_cpu(r):
            return "–" if not r else faz4_report.f(r["cpu"]["tb_cores"], 2)
        def cell_ok(r):
            return "–" if not r else ok_sym[faz4_report.sustainable(r)]
        lines.append(
            f"| {faz4_report.PATH_NAMES[p]} | {rate} | {cell_rec(ro)} | {cell_rec(rn)} | "
            f"{cell_p50(ro)} | {cell_p50(rn)} | {cell_cpu(ro)} | {cell_cpu(rn)} | {cell_ok(ro)} | {cell_ok(rn)} |"
        )

    out_path = os.path.join(ROOT, "faz4", "results", "yuk-testi-ozet-43.md")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("yazıldı: faz4/results/yuk-testi-ozet-43.md")


def faz5():
    old, new = jload("faz5/results/telegram-e2e.json"), jload("faz5/results/telegram-e2e-43.json")
    om = {r["test"]: r for r in old}
    b = ["| Sınama | 4.4 | 4.3 |", "|---|:--:|:--:|"]
    for r in new:
        o = om.get(r["test"])
        b.append(f"| {r['test']} | {'✓' if o and o['ok'] else ('✗' if o else '–')} | {'✓' if r['ok'] else '✗'} |")
    b += ["", f"4.4: {sum(1 for r in old if r['ok'])}/{len(old)}; 4.3: {sum(1 for r in new if r['ok'])}/{len(new)}"]
    write_section("faz5/results/telegram-e2e-43.md", "\n".join(b))


if __name__ == "__main__":
    steps = {"faz1": faz1, "faz2": faz2, "faz3": faz3, "faz4": faz4, "faz5": faz5}
    for name in (sys.argv[1:] or list(steps)):
        steps[name]()
