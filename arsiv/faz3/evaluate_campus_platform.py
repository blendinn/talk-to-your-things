"""Faz 3 -- Kampüs uçtan uca ölçüm (platformdaki çıktılar).

  * Tamlık: her izlenen seri için K1 çıktısı sayısı
  * Parite: platform K1 çıktısı ↔ Python referansı (kampüs ayarlarıyla)
  * Başarı: nokta/olay bazlı metrikler (K1 platform ↔ K0 çevrimdışı), olay başına alarm üretimi
  * Toplamlar: bina ve kampüs CF çıktılarının cihaz değerlerinin toplamıyla tutarlılığı

Kullanım (WSL):  bash ../faz1/wsl-run.sh evaluate_campus_platform.py
Çıktı: results/campus-e2e<ek>.md ve .json   (ek: --suffix, ör. -43; eski sonuç dosyalarının üzerine yazılmaz)
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAZ1 = os.path.abspath(os.path.join(HERE, "..", "faz1"))
sys.path.insert(0, HERE)
import evaluate_campus_offline as eco  # noqa: E402
from ttyt_client import TB, load_env  # noqa: E402

ev, k1, cc = eco.ev, eco.k1, eco.cc
ALARM_TYPE = {"temperature": "Temperature anomaly (K1)", "power_kw": "Power anomaly (K1)", "flow_lpm": "Water flow anomaly (K1)"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data", help="veri klasörü (data veya data_s2)")
    ap.add_argument("--suffix", default="", help="çıktı dosya adı eki (ör. -43)")
    ap.add_argument("--platform-label", default="", help="başlığa yazılacak platform sürümü")
    args = ap.parse_args()
    env = load_env(os.path.join(FAZ1, "config.local.env"))
    tb = TB(env["TB_URL"], env["TB_USERNAME"], env["TB_PASSWORD"])
    with open(os.path.join(HERE, "data", "ids_campus.json"), encoding="utf-8") as fh:
        ids = json.load(fh)
    series, events = eco.load(args.data)
    keys = sorted(series)

    plat, ref = {}, {}
    data_note = f" — veri seti `{args.data}`" if args.data != "data" else ""
    lines = ["# Faz 3 — Kampüs: platformda uçtan uca ölçüm" + data_note + (f" ({args.platform_label})" if args.platform_label else ""), "",
             f"Düğüm: `anomaly detection` (hat tabanı, {cc.CAMPUS_OVERRIDES}), kural zinciri `Campus K1 chain`, veri klasörü `{args.data}`. "
             "12 cihaza 4 günlük veri ~60 mesaj/sn ile (4 iş parçacığı) örnek başına bir mesaj olarak gönderildi.", ""]
    tot = miss = flag_diff = 0
    max_dz = 0.0
    for sk in keys:
        dev_name, key = sk
        s = series[sk]
        pre = cc.MONITORED[key]["prefix"]
        data = ev.fetch_series(tb, ids["devices"][dev_name], [pre + "zscore", pre + "anomaly"], s["ts"][0], s["ts"][-1])
        got = [i for i, t in enumerate(s["ts"]) if t in data[pre + "zscore"]]
        tot += len(s["ts"])
        miss += len(s["ts"]) - len(got)
        plat[sk] = [int(data[pre + "anomaly"].get(t, 0)) for t in s["ts"]]
        r = k1.run(s["values"], s["ts"], **cc.py_params(key))
        ref[sk] = r["flag"]
        for i in got:
            max_dz = max(max_dz, abs(float(data[pre + "zscore"][s["ts"][i]]) - r["z"][i]))
            flag_diff += plat[sk][i] != r["flag"][i]
    lines += ["## 1. Tamlık ve parite", "",
              f"- K1 çıktısı: {tot - miss}/{tot} örnek (eksik {miss}); izlenen seri sayısı {len(keys)}.",
              f"- Platform ↔ Python: en büyük |Δz| = {max_dz:.2e}; `anomaly` bayrağı farklı örnek: {flag_diff}.", ""]

    # başarı: K1 (platform) ve K0 (çevrimdışı)
    k0 = {sk: ev.algo_cf(series[sk]["values"], eco.K0_PARAMS)[3] for sk in keys}
    report = {"data_dir": args.data, "completeness": [tot - miss, tot], "parity": {"max_dz": max_dz, "flag_diff": flag_diff}}
    lines += ["## 2. Başarı (etiketli olaylara karşı; ilk 61 örnek ölçüm dışı)", ""]
    groups = [("tüm seriler", keys)] + [(f"yalnızca {k}", [sk for sk in keys if sk[1] == k]) for k in cc.MONITORED]
    for gname, gkeys in groups:
        res = []
        for name, fl in (("K0 (z-skoru, çevrimdışı)", k0), ("K1 (platform düğümü)", plat)):
            labels, flags, kinds, evs = eco.pool(gkeys, fl, series, events)
            r = ev.summarize(name, flags, labels, evs, 0, cc.STEP_MIN)
            r["type_point_recall"] = eco.type_recall(flags, kinds)
            res.append(r)
        lines += [f"### {gname}", "", ev.HEADER] + [ev.row(r) for r in res] + [""]
        report[gname] = res

    # alarmlar: olay başına
    alarms = {}
    for d in cc.devices():
        al = tb.req("GET", f"/api/alarm/DEVICE/{ids['devices'][d['name']]}?pageSize=1000&page=0&sortProperty=createdTime&sortOrder=ASC")
        alarms[d["name"]] = al.get("data", [])
    by_type = {}
    for lst in alarms.values():
        for a in lst:
            by_type[a["type"]] = by_type.get(a["type"], 0) + 1
    # Alarm zaman damgası: K1 bayrak öbeğinin ilk örneğinin veri zamanı. Alarmın bitiş/temizlenme zamanı işlem anı olduğundan
    # (veri zamanı değil) kapsama, telemetriden çıkarılan bayrak öbekleriyle ölçülür; her öbek için alarm olup olmadığı ayrıca kontrol edilir.
    step_ms = cc.STEP_MIN * 60000
    runs_by_series, run_alarm_ok, total_runs = {}, 0, 0
    for sk in keys:
        ts_list = series[sk]["ts"]
        runs, i = [], eco.SKIP
        while i < cc.N:
            if plat[sk][i] and not plat[sk][i - 1]:
                j = i
                while j + 1 < cc.N and plat[sk][j + 1]:
                    j += 1
                runs.append((i, j))
                i = j + 1
            else:
                i += 1
        runs_by_series[sk] = runs
        want = ALARM_TYPE[sk[1]]
        starts = {a["startTs"] for a in alarms[sk[0]] if a["type"] == want}
        total_runs += len(runs)
        run_alarm_ok += sum(1 for rs, _ in runs if ts_list[rs] in starts)
    hit_in_window, hit_cover = 0, 0
    rows = []
    for e in events:
        sk = (e["device"], e["key"])
        want = ALARM_TYPE[e["key"]]
        in_window = [a for a in alarms[e["device"]] if a["type"] == want and e["start_ts"] <= a["startTs"] <= e["end_ts"] + ev.TOL * step_ms]
        cover = [(rs, re) for rs, re in runs_by_series[sk] if rs < e["end_idx"] + ev.TOL and re >= e["start_idx"]]
        starts = {a["startTs"] for a in alarms[e["device"]] if a["type"] == want}
        covered = any(series[sk]["ts"][rs] in starts for rs, _ in cover)
        early = min(((e["start_idx"] - rs) * cc.STEP_MIN for rs, _ in cover if rs < e["start_idx"]), default=None)
        hit_in_window += bool(in_window)
        hit_cover += covered
        rows.append((e, len(in_window), covered, early))
    k1_alarms = sum(v for t, v in by_type.items() if "(K1)" in t)
    lines += ["## 3. Alarmlar (ALARM calculated field, K1 çıktısından)", "",
              f"- Toplam alarm: {sum(by_type.values())}; türe göre: {by_type}.",
              f"- K1 bayrak öbeği sayısı (ölçüm bölgesinde): {total_runs}; K1 alarm sayısı: {k1_alarms}; "
              f"alarmı bulunan öbek: {run_alarm_ok}/{total_runs} (alarm başlangıcı = öbeğin ilk örneği).",
              f"- Olayı kapsayan bir öbek için alarm üretilen olay: **{hit_cover}/{len(events)}**; "
              f"alarm başlangıcı doğrudan olay aralığında olan olay: {hit_in_window}/{len(events)} "
              "(fark: olay, daha önce başlamış bir yanlış alarm öbeğinin içinde kaldı).", "",
              "| # | cihaz | anahtar | tür | alarm başlangıcı olay aralığında | olayı kapsayan öbek için alarm | öbek olaydan kaç dk önce başladı |",
              "|---|---|---|---|---|---|---|"]
    for e, n_al, covered, early in rows:
        lines.append(f"| {e['id']} | {e['device']} | {e['key']} | {e['type']} | {n_al} | {'evet' if covered else 'hayır'} | {'-' if early is None else early} |")
    lines.append("")
    report["alarms"] = {"by_type": by_type, "flag_runs": total_runs, "runs_with_alarm": run_alarm_ok,
                        "events_covered_by_alarm": [hit_cover, len(events)], "events_alarm_start_in_window": [hit_in_window, len(events)]}

    # toplamlar
    lines += ["## 4. Toplam calculated field'lar (reprocessing sonrası)", ""]
    t0, t1 = min(s["ts"][0] for s in series.values()), max(s["ts"][-1] for s in series.values())
    dev_power = {d["slug"]: dict(zip(series[(d["name"], "power_kw")]["ts"], series[(d["name"], "power_kw")]["values"]))
                 for d in cc.devices() if d["kind"] == "energy"}
    slug_of = {b["name"]: b["slug"] for b in cc.BUILDINGS}
    bsum, max_rel = {}, 0.0
    camp_ok = 0
    camp_ts = ev.fetch_series(tb, ids["campus_id"], ["campus_power_kw"], t0, t1, entity_type="ASSET")["campus_power_kw"]
    bld = {}
    for bname, bid in ids["building_ids"].items():
        bld[bname] = ev.fetch_series(tb, bid, ["building_power_kw", "building_flow_lpm"], t0, t1, entity_type="ASSET")
        got = bld[bname]["building_power_kw"]
        for t, v in got.items():
            exp = dev_power[slug_of[bname]].get(t)
            if exp:
                max_rel = max(max_rel, abs(float(v) - exp) / abs(exp))
    lines += [f"- Bina gücü (`building_power_kw`) ↔ binanın enerji sayacı gücü: en büyük göreli fark {max_rel:.2e} "
              f"(her binada tek enerji sayacı var). Bina başına çıktı sayısı: " + ", ".join(f"{b}={len(v['building_power_kw'])}" for b, v in bld.items()) + ".",
              f"- Kampüs gücü (`campus_power_kw`) çıktı sayısı: {len(camp_ts)}."]
    diffs = []
    for t, v in camp_ts.items():
        parts = [bld[b]["building_power_kw"].get(t) for b in bld]
        if all(p is not None for p in parts):
            diffs.append(abs(float(v) - sum(float(p) for p in parts)))
    if diffs:
        lines.append(f"- Kampüs gücü ↔ üç bina gücünün toplamı: karşılaştırılan zaman damgası {len(diffs)}, en büyük mutlak fark {max(diffs):.3f} kW.")
    lines.append("")
    report["aggregation"] = {"max_rel_building_vs_meter": max_rel, "campus_points": len(camp_ts), "campus_vs_sum_max_abs": max(diffs) if diffs else None}

    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    with open(os.path.join(HERE, "results", f"campus-e2e{args.suffix}.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(HERE, "results", f"campus-e2e{args.suffix}.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
