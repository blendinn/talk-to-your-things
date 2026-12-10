"""Compare every taban platform UI locale file against en_US (key coverage + untranslated copies)."""
import glob
import json
import os
import sys
from collections import Counter

locale_dir = sys.argv[1]


def flat(obj, prefix=""):
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(flat(v, f"{prefix}.{k}" if prefix else k))
    else:
        out[prefix] = obj
    return out


def load(path):
    with open(path, encoding="utf-8") as fh:
        return flat(json.load(fh))


en = load(os.path.join(locale_dir, "locale.constant-en_US.json"))
print("en_US leaf keys:", len(en))
print(f"{'locale':8} {'keys':>6} {'missing':>8} {'same_as_en(len>3)':>18} {'coverage%':>10}")
tr_missing = []
tr_same = []
for path in sorted(glob.glob(os.path.join(locale_dir, "locale.constant-*.json"))):
    code = os.path.basename(path)[len("locale.constant-"):-5]
    t = load(path)
    missing = [k for k in en if k not in t]
    same = [k for k in en if k in t and isinstance(en[k], str) and len(en[k]) > 3 and t[k] == en[k]]
    cov = 100.0 * (len(en) - len(missing)) / len(en)
    print(f"{code:8} {len(t):>6} {len(missing):>8} {len(same):>18} {cov:>9.1f}")
    if code == "tr_TR":
        tr_missing, tr_same = missing, same

print()
print("tr_TR missing keys by top-level section:", Counter(k.split('.')[0] for k in tr_missing).most_common(15))
print("tr_TR same-as-English by top-level section:", Counter(k.split('.')[0] for k in tr_same).most_common(15))
print("sample tr_TR missing:", tr_missing[:8])
