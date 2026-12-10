"""Faz 5 -- Türkçe çeviride eksik anahtarları çıkarır.

Kaynak: kurulu arayüzdeki gerçek dosyalar (WSL: /opt/tbsrc/ui-extract/public/assets/locale/, taban platform jar'ından çıkarıldı).
Çıktı: missing-en.json  (düz sözlük: "bolum.alt.anahtar" -> İngilizce metin), eksik-ozet.txt

Kullanım (WSL):  python3 extract_missing.py
"""
import json
import os
from collections import Counter

LOCALE_DIR = "/opt/tbsrc/ui-extract/public/assets/locale"
HERE = os.path.dirname(os.path.abspath(__file__))


def flatten(node, prefix=""):
    out = {}
    for key, value in node.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            out.update(flatten(value, path))
        else:
            out[path] = value
    return out


def main():
    with open(os.path.join(LOCALE_DIR, "locale.constant-en_US.json"), encoding="utf-8") as fh:
        en = json.load(fh)
    with open(os.path.join(LOCALE_DIR, "locale.constant-tr_TR.json"), encoding="utf-8") as fh:
        tr = json.load(fh)
    fe, ft = flatten(en), flatten(tr)
    dotted = [k for k in fe if any("." in part for part in [k.split(".")[-1]])]
    missing = {k: v for k, v in fe.items() if k not in ft}
    extra = [k for k in ft if k not in fe]
    non_str = [k for k, v in missing.items() if not isinstance(v, str)]
    sections = Counter(k.split(".")[0] for k in missing)
    chars = sum(len(v) for v in missing.values() if isinstance(v, str))
    with open(os.path.join(HERE, "missing-en.json"), "w", encoding="utf-8") as fh:
        json.dump(missing, fh, ensure_ascii=False, indent=0)
    lines = [f"en_US anahtar: {len(fe)}  tr_TR anahtar: {len(ft)}  eksik: {len(missing)}  tr'de fazla (en'de yok): {len(extra)}",
             f"eksik metin toplamı: {chars} karakter; string olmayan değer: {len(non_str)}",
             "bölüm bazında eksik: " + ", ".join(f"{s}={n}" for s, n in sections.most_common())]
    with open(os.path.join(HERE, "eksik-ozet.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
