"""Faz 5 & C1 -- Elle yazılan çevirileri (tr-*.json, düz sözlükler) tr_TR dosyasıyla birleştirir ve doğrular.

Denetimler (hata varsa çıkış kodu 1, dosya yazılmaz):
  * her çeviri anahtarı eksik listesinde var mı (4.3 kipinde yalnızca 4.3'te eksik olanlar alınır), değer boş değil mi
  * yer tutucular birebir korunmuş mu: {{x}}, {x}, ${x}, $[x], <etiket>, &#123; varlıkları, ICU plural/select değişken adları
  * JSON geçerli, yol çakışması yok (bir anahtar hem yaprak hem nesne olamaz)
`language.locales.*` değerleri (dillerin kendi adları) olduğu gibi kopyalanır.
Çıktı: merged/locale.constant-tr_TR.json ve merge-ozet.txt (veya --out-dir ile hedef klasöre).

Kullanım (WSL):
  python3 merge_tr.py [--with-agent]
  python3 merge_tr.py --43 [--rebrand] [--out-dir /hedef/assets/locale]
"""
import argparse
import glob
import json
import os
import re
import sys

DEFAULT_LOCALE_DIR_44 = "/opt/tbsrc/ui-extract/public/assets/locale"
DEFAULT_LOCALE_DIR_43 = "/opt/tbsrc/thingsboard-4.3/ui-ngx/src/assets/locale"
HERE = os.path.dirname(os.path.abspath(__file__))

PLACEHOLDER_RES = [
    re.compile(r"\{\{[^}]*\}\}"),          # {{ name }}
    re.compile(r"\$\{[^}]*\}"),            # ${key}
    re.compile(r"\$\[[^\]]*\]"),           # $[key]
    re.compile(r"</?[a-zA-Z][^>]*>"),      # HTML etiketleri
    re.compile(r"&#\d+;"),                 # &#123;
]
ICU_VAR = re.compile(r"\{\s*(\w+)\s*(?:,\s*(?:plural|select)\b)")
SIMPLE_VAR = re.compile(r"(?<![\{\$])\{(\w+)\}")


def tokens(text, normalize_links=False):
    found = []
    for rx in PLACEHOLDER_RES:
        for m in rx.findall(text):
            cleaned = re.sub(r"\s+", "", m)
            if normalize_links and cleaned.startswith("<a"):
                cleaned = "<a>"
            found.append(cleaned)
    found += ["icu:" + m for m in ICU_VAR.findall(text)]
    found += ["var:" + m for m in SIMPLE_VAR.findall(text)]
    return sorted(found)


def flatten(node, prefix=""):
    out = {}
    for key, value in node.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            out.update(flatten(value, path))
        else:
            out[path] = value
    return out


def set_path(tree, path, value):
    parts = path.split(".")
    cur = tree
    for part in parts[:-1]:
        nxt = cur.setdefault(part, {})
        if not isinstance(nxt, dict):
            raise ValueError(f"yol çakışması: {path} ('{part}' bir yaprak)")
        cur = nxt
    if isinstance(cur.get(parts[-1]), dict):
        raise ValueError(f"yol çakışması: {path} (zaten bir nesne)")
    cur[parts[-1]] = value


def rebrand_value(val: str) -> tuple:
    """Dizgedeki ThingsBoard / thingsboard.io ifadelerini Talk to Your Things / yerel belgeye çevirir."""
    orig = val
    # Önce URL eşleşmelerini yerel belge sayfasına çevir
    val = re.sub(r"https?://(?:www\.)?thingsboard\.io[^\s'\"<>]*", "/static/ttyt-docs/index.html", val, flags=re.IGNORECASE)
    val = re.sub(r"\bthingsboard\.io\b", "ttyt.local", val, flags=re.IGNORECASE)
    val = re.sub(r"ThingsBoard\s+IoT\s+Hub", "Talk to Your Things Çözüm Merkezi", val, flags=re.IGNORECASE)
    val = re.sub(r"ThingsBoard\s*\n?\s*Professional\s+Edition", "Talk to Your Things Kurumsal", val, flags=re.IGNORECASE)
    val = re.sub(r"ThingsBoard", "Talk to Your Things", val, flags=re.IGNORECASE)
    return val, (1 if val != orig else 0)


def rebrand_tree(node):
    changed = 0
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            nv, c = rebrand_tree(v)
            out[k] = nv
            changed += c
        return out, changed
    if isinstance(node, str):
        return rebrand_value(node)
    return node, 0


def parse_args(argv):
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--with-agent", action="store_true", help="tr-agent-*.json dosyalarını dahil et")
    ap.add_argument("--43", dest="mode_43", action="store_true", help="ThingsBoard CE 4.3 dil dosyalarıyla birleştir")
    ap.add_argument("--locale-dir", default="", help="Kaynak locale dizini")
    ap.add_argument("--out-dir", default="", help="Çıktı locale dizini (varsayılan: faz5/locale/merged)")
    ap.add_argument("--rebrand", action="store_true", help="'ThingsBoard' geçen dizgeleri 'Talk to Your Things' yap")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    locale_dir = args.locale_dir or (DEFAULT_LOCALE_DIR_43 if args.mode_43 else DEFAULT_LOCALE_DIR_44)
    out_dir = args.out_dir or os.path.join(HERE, "merged")

    with open(os.path.join(locale_dir, "locale.constant-en_US.json"), encoding="utf-8") as fh:
        en_tree = json.load(fh)
    with open(os.path.join(locale_dir, "locale.constant-tr_TR.json"), encoding="utf-8") as fh:
        tr = json.load(fh)

    en_flat = flatten(en_tree)
    tr_flat = flatten(tr)

    if args.mode_43:
        missing = {k: v for k, v in en_flat.items() if k not in tr_flat}
        files = sorted(glob.glob(os.path.join(HERE, "tr-[0-9]*.json")))
    else:
        with open(os.path.join(HERE, "missing-en.json"), encoding="utf-8") as fh:
            missing = json.load(fh)
        files = [p for p in sorted(glob.glob(os.path.join(HERE, "tr-[0-9]*.json")))
                 if not os.path.basename(p).startswith("tr-06-43")]

    if args.with_agent:
        files += sorted(glob.glob(os.path.join(HERE, "tr-agent-*.json")))

    raw_trans = {}
    for path in files:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        dup = set(data) & set(raw_trans)
        if dup:
            print(f"UYARI {os.path.basename(path)}: önceki dosyalarda da var, üzerine yazılıyor: {sorted(dup)[:3]}")
        raw_trans.update(data)

    # 4.3 kipinde 4.4'e özgü (4.3 en_US'ta bulunmayan veya zaten 4.3 tr_TR'de bulunan) anahtarlar süzülür
    if args.mode_43:
        trans = {k: v for k, v in raw_trans.items() if k in missing}
    else:
        trans = dict(raw_trans)

    for key, value in missing.items():
        if key.startswith("language.locales."):
            trans.setdefault(key, value)

    errors = []
    unknown = sorted(set(trans) - set(missing))
    if unknown:
        errors.append(f"eksik listesinde olmayan çeviri anahtarı ({len(unknown)}): {unknown[:5]}")
    for key, value in trans.items():
        if key not in missing:
            continue
        if not isinstance(value, str) or not value.strip():
            errors.append(f"boş çeviri: {key}")
            continue
        if tokens(missing[key], normalize_links=args.mode_43) != tokens(value, normalize_links=args.mode_43):
            errors.append(
                f"yer tutucu uyuşmazlığı: {key}\n"
                f"    en: {tokens(missing[key], normalize_links=args.mode_43)}\n"
                f"    tr: {tokens(value, normalize_links=args.mode_43)}"
            )
    expected = {
        k for k in missing
        if (args.with_agent or not k.startswith("agent."))
        and not (args.mode_43 and k.startswith("ce-grant."))
    }
    not_done = sorted(expected - set(trans))
    if not_done:
        errors.append(f"çevrilmemiş ({len(not_done)}): {not_done[:8]}")

    summary = [
        f"çeviri dosyası: {len(files)}, uygulanan anahtar: {len(trans)}, beklenen: {len(expected)}, çevrilmemiş: {len(not_done)}"
    ]
    if errors:
        summary += ["HATALAR:"] + errors
        print("\n".join(summary))
        sys.exit(1)

    merged = json.loads(json.dumps(tr))
    for key, value in trans.items():
        set_path(merged, key, value)

    # Hakkında penceresi için özel anahtarlar (yalnızca --rebrand kipinde eklenir)
    if args.rebrand:
        merged, tr_rebranded = rebrand_tree(merged)
        en_rebranded_tree, en_rebranded = rebrand_tree(json.loads(json.dumps(en_tree)))
        set_path(merged, "about.menu-title", "Hakkında")
        set_path(merged, "about.dialog-title", "Talk to Your Things Hakkında")
        set_path(merged, "about.docs-link", "Kullanım Rehberi")
        set_path(merged, "login.sign-in", "Giriş Yap")
        set_path(en_rebranded_tree, "about.menu-title", "About")
        set_path(en_rebranded_tree, "about.dialog-title", "About Talk to Your Things")
        set_path(en_rebranded_tree, "about.docs-link", "Documentation")
        summary.append(f"marka dönüşümü (--rebrand): tr_TR={tr_rebranded} dizge, en_US={en_rebranded} dizge 'Talk to Your Things' yapıldı")

    os.makedirs(out_dir, exist_ok=True)
    tr_out = os.path.join(out_dir, "locale.constant-tr_TR.json")
    with open(tr_out, "w", encoding="utf-8") as fh:
        json.dump(merged, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    if args.rebrand:
        en_out = os.path.join(out_dir, "locale.constant-en_US.json")
        with open(en_out, "w", encoding="utf-8") as fh:
            json.dump(en_rebranded_tree, fh, ensure_ascii=False, indent=2)
            fh.write("\n")

    en_keys = set(en_flat)
    have = set(flatten(merged))
    summary.append(
        f"birleşik tr_TR: {len(have)} anahtar; en_US: {len(en_keys)}; "
        f"kapsam: {100 * len(have & en_keys) / len(en_keys):.2f}%; hâlâ eksik: {len(en_keys - have)}"
    )
    ozet_file = "merge-ozet-43.txt" if args.mode_43 else "merge-ozet.txt"
    if out_dir == os.path.join(HERE, "merged") and not args.mode_43:
        with open(os.path.join(HERE, ozet_file), "w", encoding="utf-8") as fh:
            fh.write("\n".join(summary) + "\n")
    elif args.mode_43:
        with open(os.path.join(out_dir, ozet_file), "w", encoding="utf-8") as fh:
            fh.write("\n".join(summary) + "\n")
    print("\n".join(summary))


if __name__ == "__main__":
    main()
