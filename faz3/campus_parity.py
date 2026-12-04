"""Faz 3 -- Kampüs serilerinde Java dedektörü (hat tabanı dahil) ↔ Python referansı parite testi.

Her izlenen seri için CSV yazar, Faz 2'de derlenen Java ParityRunner'ı çalıştırır ve çıktıyı k1_reference ile karşılaştırır.
Önkoşul: faz2/anomaly-node/build-offline.sh çalıştırılmış olmalı (/opt/tbsrc/k1-build/main ve test).

Kullanım:  python3 campus_parity.py [--data data] [--data data_s2]
"""
import argparse
import csv
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import evaluate_campus_offline as eco  # noqa: E402

k1, cc = eco.k1, eco.cc
CP = "/opt/tbsrc/k1-build/main:/opt/tbsrc/k1-build/test"
RUNNER = "com.ttyt.rule.analytics.ParityRunner"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", action="append", default=None)
    args = ap.parse_args()
    failed = False
    for d in args.data or ["data", "data_s2"]:
        if not os.path.exists(os.path.join(HERE, d, "samples.csv")):
            continue
        series, _ = eco.load(d)
        tot_flag = tot_rule = n_all = 0
        max_dz = 0.0
        with tempfile.TemporaryDirectory() as tmp:
            for sk in sorted(series):
                s = series[sk]
                cfg = cc.node_config(sk[1])
                src, out = os.path.join(tmp, "in.csv"), os.path.join(tmp, "out.csv")
                with open(src, "w", newline="", encoding="utf-8") as fh:
                    w = csv.writer(fh)
                    w.writerow(["seq", "ts_ms", "value"])
                    for i, (t, v) in enumerate(zip(s["ts"], s["values"])):
                        w.writerow([i, t, repr(v)])
                cmd = ["java", "-cp", CP, RUNNER, src, out, str(cfg["harmonics"]),
                       f"basis={cfg['seasonalBasis']}", f"knots={cfg['hatKnots']}", f"warmup={cfg['warmupSamples']}",
                       f"maxFlagRun={cfg['maxFlagRun']}", f"flatWindow={cfg['flatWindow']}", f"flatStd={cfg['flatStd']}"]
                subprocess.run(cmd, check=True, capture_output=True)
                ref = k1.run(s["values"], s["ts"], **cc.py_params(sk[1]))
                with open(out, encoding="utf-8") as fh:
                    rows = list(csv.DictReader(fh))
                assert len(rows) == len(ref["z"])
                for i, r in enumerate(rows):
                    max_dz = max(max_dz, abs(float(r["z"]) - ref["z"][i]))
                    tot_flag += int(r["flag"]) != ref["flag"][i]
                    tot_rule += int(r["rule"]) != ref["rule"][i]
                n_all += len(rows)
        print(f"PARITY {d}: {len(series)} seri, {n_all} örnek, max|dz|={max_dz:.3e}, flag_diff={tot_flag}, rule_diff={tot_rule}")
        failed |= bool(tot_flag or tot_rule or max_dz > 1e-9)
    if failed:
        sys.exit("PARITY BAŞARISIZ")


if __name__ == "__main__":
    main()
