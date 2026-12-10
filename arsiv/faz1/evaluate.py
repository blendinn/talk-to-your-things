"""Faz 1 -- Kademe 0 anomali tespitinin başarısını ölçer.

1) Platformdan CF çıktılarını (zscore, wstd, flat, anomaly) ve alarmları çeker.
2) Aynı algoritmayı çevrimdışı (Python) çalıştırıp platform çıktısıyla karşılaştırır (parite testi).
3) Gerçek etiketlerle karşılaştırıp nokta ve olay bazında metrik hesaplar; eşik taraması yapar.
4) Karşılaştırma için basit bir EWMA yöntemini çevrimdışı ölçer.

Çıktı: results/faz1-sonuclar.md ve results/faz1-sonuclar.json
Kullanım (WSL):  bash wsl-run.sh evaluate.py [--offline-only] [--suffix -43] [--platform-label "taban platform 4.3.1.9"]
  --suffix: çıktı dosya adlarına eklenir (ör. -43 -> faz1-sonuclar-43.md); eski (4.4) sonuç dosyalarının üzerine yazılmaz.
"""
import argparse
import csv
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ttyt_client import TB, load_env  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
RES = os.path.join(HERE, "results")
TYPES = ["spike", "level_shift", "drift", "stuck"]
TOL = 5  # olay bitişinden sonra kabul edilen gecikme (örnek)


# ---------------------------------------------------------------- veri
def load_dataset():
    with open(os.path.join(DATA, "dataset.csv"), encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    return ([float(r["temperature"]) for r in rows], [int(r["ts_ms"]) for r in rows],
            [int(r["label"]) for r in rows])


def fetch_series(tb, dev, keys, t0, t1, entity_type="DEVICE"):
    out = {k: {} for k in keys}
    cursor = t0
    while cursor <= t1:
        end = min(cursor + 86400000, t1 + 1)  # endTs dışlayıcı (exclusive): son örneği kaçırmamak için t1 + 1
        data = tb.req("GET", f"/api/plugins/telemetry/{entity_type}/{dev}/values/timeseries?keys={','.join(keys)}"
                             f"&startTs={cursor}&endTs={end}&limit=100000&agg=NONE&useStrictDataTypes=true",
                      timeout=120)
        for k in keys:
            for p in data.get(k, []):
                out[k][p["ts"]] = p["value"]
        cursor = end
    return out


# ---------------------------------------------------------------- algoritmalar
def std_pop(xs):
    m = sum(xs) / len(xs)
    return m, math.sqrt(sum((v - m) ** 2 for v in xs) / len(xs))


def algo_cf(values, p):
    """Platformdaki SCRIPT CF'nin birebir Python karşılığı."""
    n = len(values)
    z, wstd, flat, anomaly = [0.0] * n, [0.0] * n, [0] * n, [0] * n
    for i in range(n):
        win = values[max(0, i - p["window"] + 1): i + 1]
        last = values[max(0, i - p["short"] + 1): i + 1]
        if len(win) >= p["min_count"]:
            m, s = std_pop(win)
            wstd[i] = s
            if s > p["std_floor"]:
                z[i] = (win[-1] - m) / s
        if len(last) >= p["short"] and std_pop(last)[1] < p["flat_std"]:
            flat[i] = 1
        anomaly[i] = 1 if (abs(z[i]) >= p["z_threshold"] or flat[i] == 1) else 0
    return z, wstd, flat, anomaly


def algo_ewma(values, flat, alpha=0.05, k=3.5, warm=60):
    """Karşılaştırma: EWMA ortalama/varyans, anormal noktalarda güncellemeyi durdurur; donma kuralı aynı."""
    n = len(values)
    mean, var = std_pop(values[:warm])[0], std_pop(values[:warm])[1] ** 2
    flags = [0] * n
    for i in range(warm, n):
        e = values[i] - mean
        sd = math.sqrt(var) if var > 1e-12 else 1e-6
        hit = abs(e) / sd >= k
        flags[i] = 1 if (hit or flat[i] == 1) else 0
        if not hit:
            mean += alpha * e
            var = (1 - alpha) * (var + alpha * e * e)
    return flags


# ---------------------------------------------------------------- metrikler
def point_metrics(flags, labels, lo):
    tp = fp = fn = tn = 0
    for i in range(lo, len(labels)):
        f, lab = flags[i], labels[i]
        if f and lab:
            tp += 1
        elif f:
            fp += 1
        elif lab:
            fn += 1
        else:
            tn += 1
    pr = tp / (tp + fp) if tp + fp else 0.0
    rc = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * pr * rc / (pr + rc) if pr + rc else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": pr, "recall": rc, "f1": f1}


def event_metrics(flags, events, n, lo, step_min):
    detail = []
    for ev in events:
        s, e = ev["start_idx"], ev["end_idx"]
        hit = next((i for i in range(s, min(e + TOL, n)) if flags[i]), None)
        detail.append({"id": ev["id"], "type": ev["type"], "start": s, "length": e - s,
                       "detected": hit is not None,
                       "delay_min": (hit - s) * step_min if hit is not None else None})
    by_type = {t: [sum(1 for d in detail if d["type"] == t and d["detected"]),
                   sum(1 for d in detail if d["type"] == t)] for t in TYPES}
    delays = sorted(d["delay_min"] for d in detail if d["detected"])
    near = [False] * n
    for ev in events:
        for i in range(ev["start_idx"], min(ev["end_idx"] + TOL, n)):
            near[i] = True
    episodes, last = 0, -10
    for i in range(lo, n):
        if flags[i] and not near[i]:
            if i - last > 3:
                episodes += 1
            last = i
    days = (n - lo) * step_min / 1440.0
    return {
        "detected": sum(1 for d in detail if d["detected"]), "total": len(detail), "by_type": by_type,
        "median_delay_min": delays[len(delays) // 2] if delays else None,
        "false_episodes": episodes, "false_episodes_per_day": episodes / days, "detail": detail,
    }


def summarize(name, flags, labels, events, lo, step_min):
    pm = point_metrics(flags, labels, lo)
    em = event_metrics(flags, events, len(labels), lo, step_min)
    return {"name": name, "point": pm, "event": em}


def row(r):
    pm, em = r["point"], r["event"]
    bt = " / ".join(f"{em['by_type'][t][0]}/{em['by_type'][t][1]}" for t in TYPES)
    delay = "-" if em["median_delay_min"] is None else f"{em['median_delay_min']:.0f}"
    return (f"| {r['name']} | {pm['precision']:.2f} | {pm['recall']:.2f} | {pm['f1']:.2f} | "
            f"{em['detected']}/{em['total']} | {bt} | {delay} | {em['false_episodes']} "
            f"({em['false_episodes_per_day']:.1f}) |")


HEADER = ("| Yöntem | Kesinlik | Duyarlılık | F1 | Olay tespiti | tür bazında (spike / kayma / sürüklenme / donma) "
          "| Medyan gecikme (dk) | Yanlış alarm olayı (günlük) |\n|---|---|---|---|---|---|---|---|")


# ---------------------------------------------------------------- ana akış
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline-only", action="store_true", help="platforma bağlanma, yalnızca çevrimdışı ölçüm")
    ap.add_argument("--suffix", default="", help="çıktı dosya adı eki (ör. -43)")
    ap.add_argument("--platform-label", default="", help="başlığa yazılacak platform sürümü")
    args = ap.parse_args()
    os.makedirs(RES, exist_ok=True)

    values, ts, labels = load_dataset()
    with open(os.path.join(DATA, "events.json"), encoding="utf-8") as fh:
        meta = json.load(fh)
    with open(os.path.join(DATA, "ids.json"), encoding="utf-8") as fh:
        ids = json.load(fh)
    events, params, n = meta["events"], ids["params"], len(values)
    step_min = meta["step_s"] / 60.0
    lo = params["window"]  # pencere dolmadan önceki örnekler ölçüme dahil değil

    z_off, wstd_off, flat_off, an_off = algo_cf(values, params)
    report = {"n": n, "events": len(events), "labeled_points": sum(labels), "params": params}
    title = "# Faz 1 — Kademe 0 anomali tespiti: ölçüm sonuçları"
    if args.platform_label:
        title += f" ({args.platform_label})"
    lines = [title, ""]
    lines += [f"- Veri: {n} örnek ({n * step_min / 1440:.0f} gün, {step_min:.0f} dk aralık), {len(events)} anomali olayı, "
              f"{sum(labels)} etiketli örnek (%{100.0 * sum(labels) / n:.1f}).",
              f"- Olaylar: " + ", ".join(f"{t} {sum(1 for e in events if e['type'] == t)}" for t in TYPES) + ".",
              f"- Algoritma: son {params['window']} örnek penceresinde z-skoru (eşik {params['z_threshold']}) "
              f"+ son {params['short']} örnek std < {params['flat_std']} ise donma. Ölçüm, pencere dolduktan sonraki örneklerde "
              f"(indeks ≥ {lo}); bir olay, bitişinden sonraki {TOL} örnek içinde işaretlenirse 'tespit edildi' sayılır.", ""]

    z_pf, flat_pf, an_pf, missing = z_off, flat_off, an_off, 0
    src = "çevrimdışı"
    if not args.offline_only:
        env = load_env(os.path.join(HERE, "config.local.env"))
        tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
        series = fetch_series(tb, ids["device_id"], ["zscore", "wstd", "flat", "anomaly"], ts[0], ts[-1])
        missing = sum(1 for t in ts if t not in series["zscore"])
        got = [i for i in range(n) if ts[i] in series["zscore"]]
        z_pf = [float(series["zscore"].get(ts[i], 0.0)) for i in range(n)]
        flat_pf = [int(series["flat"].get(ts[i], 0)) for i in range(n)]
        an_pf = [int(series["anomaly"].get(ts[i], 0)) for i in range(n)]
        src = "platform (taban platform CF)"
        diffs = [abs(z_pf[i] - z_off[i]) for i in got]
        bad_z = sum(1 for d in diffs if d > 1e-6)
        bad_an = sum(1 for i in got if an_pf[i] != an_off[i])
        bad_fl = sum(1 for i in got if flat_pf[i] != flat_off[i])
        lines += ["## 1. Parite testi (platform CF çıktısı ↔ çevrimdışı Python)", "",
                  f"- Platformda çıktısı olan örnek: {len(got)}/{n} (eksik: {missing}).",
                  f"- zscore: en büyük mutlak fark {max(diffs) if diffs else float('nan'):.2e}; 1e-6'dan büyük fark: {bad_z}.",
                  f"- anomaly bayrağı farklı olan örnek: {bad_an}; flat bayrağı farklı olan örnek: {bad_fl}.", ""]
        report["parity"] = {"got": len(got), "missing": missing, "max_abs_diff_z": max(diffs) if diffs else None,
                            "z_mismatch": bad_z, "anomaly_mismatch": bad_an, "flat_mismatch": bad_fl}
        alarms = tb.req("GET", f"/api/alarm/DEVICE/{ids['device_id']}?pageSize=1000&page=0"
                               f"&sortProperty=createdTime&sortOrder=ASC")
        al = alarms.get("data", [])
        in_range = sum(1 for a in al if ts[0] <= (a.get("startTs") or 0) <= ts[-1])
        stat = {}
        for a in al:
            stat[a.get("status")] = stat.get(a.get("status"), 0) + 1
        runs = sum(1 for i in range(max(lo, 1), n) if an_pf[i] and not an_pf[i - 1])
        report["alarms"] = {"total": alarms.get("totalElements"), "status": stat, "start_in_data_range": in_range,
                            "flag_runs_in_full_series": runs}
        lines += ["## 2. Alarmlar (ALARM calculated field)", "",
                  f"- Toplam alarm: {alarms.get('totalElements')}; durum dağılımı: {stat}.",
                  f"- Başlangıç zamanı veri aralığı içinde olan alarm: {in_range} "
                  f"(geri kalanlar alarmın işlendiği an ile zamanlanmış demektir).",
                  f"- Tam çıktı serisinde (anomaly=1) ardışık bayrak öbeği sayısı: {runs}. Her öbek bir alarm üretmeli; "
                  f"alarmlar canlı akıştan geldiği ve canlı akışta bazı çıktılar atlandığı için sayılar birebir eşleşmeyebilir.", ""]

    # --- platform (K0) sonuçları + eşik taraması
    lines += [f"## 3. Kademe 0 sonuçları (kaynak: {src})", "", HEADER]
    results = []
    base = summarize(f"K0 z>={params['z_threshold']} + donma ({src})", an_pf, labels, events, lo, step_min)
    results.append(base)
    zonly = [1 if abs(z_pf[i]) >= params["z_threshold"] else 0 for i in range(n)]
    results.append(summarize("yalnızca z-skoru (donma kuralı yok)", zonly, labels, events, lo, step_min))
    for thr in (2.5, 3.5, 4.0, 5.0):
        flags = [1 if (abs(z_pf[i]) >= thr or flat_pf[i] == 1) else 0 for i in range(n)]
        results.append(summarize(f"z>={thr} + donma", flags, labels, events, lo, step_min))
    ew = algo_ewma(values, flat_off)
    results.append(summarize("karşılaştırma: EWMA (α=0.05, k=3.5) + donma", ew, labels, events, lo, step_min))
    lines += [row(r) for r in results]
    lines += ["", "## 4. Olay bazında sonuç (Kademe 0, eşik "
              f"{params['z_threshold']})", "",
              "Not: 'yalnızca z' sütununda gecikme olay uzunluğuna yakınsa, olay içinde değil bittikten sonraki "
              "geri dönüş sıçramasında yakalanmış demektir.", "",
              "| # | tür | başlangıç idx | uzunluk | K0 tespit | K0 gecikme (dk) | yalnızca z gecikme (dk) |",
              "|---|---|---|---|---|---|---|"]
    zdet = {d["id"]: d for d in results[1]["event"]["detail"]}
    for d in base["event"]["detail"]:
        zd = zdet[d["id"]]["delay_min"]
        lines.append(f"| {d['id']} | {d['type']} | {d['start']} | {d['length']} | "
                     f"{'evet' if d['detected'] else 'hayır'} | {'-' if d['delay_min'] is None else int(d['delay_min'])} | "
                     f"{'-' if zd is None else int(zd)} |")
    report["results"] = results

    with open(os.path.join(RES, f"faz1-sonuclar{args.suffix}.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(RES, f"faz1-sonuclar{args.suffix}.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
