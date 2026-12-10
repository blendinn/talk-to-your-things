"""Faz 2 -- Java dedektörünün çıktısını Python referansıyla karşılaştırır (parite testi).

Kullanım:  python3 parity_check.py <veri-klasörü> <java-çıktı.csv> [--harmonics N]
Çıktı: farkların özeti (stdout). Sonuç satırı:  PARITY n=... max|dz|=... flag_diff=... rule_diff=...
"""
import argparse
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import k1_reference as k1  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir")
    ap.add_argument("java_csv")
    ap.add_argument("--harmonics", type=int, default=1)
    args = ap.parse_args()

    with open(os.path.join(args.data_dir, "dataset.csv"), encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    values = [float(r["temperature"]) for r in rows]
    ts = [int(r["ts_ms"]) for r in rows]
    ref = k1.run(values, ts, harmonics=args.harmonics)
    with open(args.java_csv, encoding="utf-8") as fh:
        jv = list(csv.DictReader(fh))
    if len(jv) != len(ref["z"]):
        print(f"PARITY HATA: satır sayısı farklı (java {len(jv)}, python {len(ref['z'])})")
        sys.exit(1)

    max_dz = max_db = max_ds = 0.0
    flag_diff = rule_diff = 0
    first_diff = None
    for i, row in enumerate(jv):
        dz = abs(float(row["z"]) - ref["z"][i])
        max_dz = max(max_dz, dz)
        max_db = max(max_db, abs(float(row["baseline"]) - ref["baseline"][i]))
        max_ds = max(max_ds, abs(float(row["sigma"]) - ref["sigma"][i]))
        if int(row["flag"]) != ref["flag"][i]:
            flag_diff += 1
            first_diff = first_diff if first_diff is not None else i
        if int(row["rule"]) != ref["rule"][i]:
            rule_diff += 1
    print(f"PARITY n={len(jv)} max|dz|={max_dz:.3e} max|dbaseline|={max_db:.3e} max|dsigma|={max_ds:.3e} "
          f"flag_diff={flag_diff} rule_diff={rule_diff} first_flag_diff_idx={first_diff}")


if __name__ == "__main__":
    main()
