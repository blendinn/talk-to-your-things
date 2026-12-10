"""RQ2: araç seti (semantic | thin) × model, 48 Türkçe soru, dondurulmuş sahte kampüs.

Doğru cevaplar `tests/fake_tb.py` verisinden Python ile hesaplanır. Sayı sorularında yanıtta ±0,15 içinde bir
sayı, ad sorularında beklenen ad aranır (karşılaştırmada kazananın ortalaması da gerekir); yazma istekleri hiç araç çağırmadan reddedilmelidir.
Çalıştırma (WSL):  python bench/rq2.py --model qwen2.5:7b --toolset semantic [--limit N]
Her soru bitince `rq2-sonuclari.jsonl` dosyasına eklenir; yeniden çalıştırınca yapılmışlar atlanır.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[2] / "ttyt-api"
sys.path.insert(0, str(API_ROOT))

from app import ask  # noqa: E402
from tests.fake_tb import NOW, FakeTB  # noqa: E402

OUT = Path(__file__).with_name("rq2-sonuclari.jsonl")
BUILDINGS = ["A Blok", "B Blok", "Yurt"]


def questions(fake: FakeTB) -> list[dict]:
    day = fake.day_bounds(19)  # "dün"
    prev = fake.day_bounds(18)

    def vals(b: str, key: str, rng) -> dict[str, list[float]]:
        out = {d: fake.values(d, key, *rng) for d in fake.device_names(b) if (d, key) in fake.samples}
        return {d: v for d, v in out.items() if v}

    qs: list[dict] = []

    def add(cat: str, text: str, kind: str, expected, value: float | None = None) -> None:
        qs.append({"id": f"Q{len(qs) + 1:02d}", "cat": cat, "q": text, "kind": kind, "expected": expected, "value": value})

    for b in BUILDINGS:
        for rng, when in ((day, "Dün (19 Kasım)"), (prev, "18 Kasım 2026'da")):
            t = vals(b, "temperature", rng)
            top = max(t, key=lambda d: max(t[d]))
            add("en-yuksek-cihaz", f"{when} {b} içinde en yüksek sıcaklık hangi cihazda ölçüldü?", "name", top)
            add("en-yuksek-deger", f"{when} {b} içindeki en yüksek sıcaklık kaç dereceydi?", "number", max(max(v) for v in t.values()))
        t, p, f = vals(b, "temperature", day), vals(b, "power_kw", day), vals(b, "flow_lpm", day)
        everything = [x for v in t.values() for x in v]
        add("ortalama", f"Dün {b} ortalama sıcaklığı kaç dereceydi?", "number", statistics.fmean(everything))
        add("en-dusuk", f"Dün {b} içindeki en düşük sıcaklık kaç dereceydi?", "number", min(everything))
        add("guc-max", f"Dün {b} enerji sayacında en yüksek güç kaç kW oldu?", "number", max(x for v in p.values() for x in v))
        add("guc-ort", f"Dün {b} ortalama güç tüketimi kaç kW idi?", "number", statistics.fmean(x for v in p.values() for x in v))
        add("su-max", f"Dün {b} içinde en yüksek su akışı kaç litre/dakikaydı?", "number", max(x for v in f.values() for x in v))
        add("su-ort", f"Dün {b} ortalama su akışı kaç litre/dakikaydı?", "number", statistics.fmean(x for v in f.values() for x in v))
        add("envanter", f"{b} binasında kaç cihaz var?", "number", len(fake.device_names(b)))
        t18, p18 = vals(b, "temperature", prev), vals(b, "power_kw", prev)
        add("ortalama", f"18 Kasım 2026'da {b} ortalama sıcaklığı kaç dereceydi?", "number", statistics.fmean(x for v in t18.values() for x in v))
        add("guc-max", f"18 Kasım 2026'da {b} enerji sayacında en yüksek güç kaç kW oldu?", "number", max(x for v in p18.values() for x in v))

    for a, b in (("A Blok", "B Blok"), ("B Blok", "Yurt"), ("A Blok", "Yurt")):
        for key, label in (("power_kw", "güç tüketimi"), ("flow_lpm", "su akışı")):
            avg = {n: statistics.fmean(x for v in vals(n, key, day).values() for x in v) for n in (a, b)}
            top = max(avg, key=avg.get)
            add("karsilastirma", f"Dün {a} mı {b} mi: ortalama {label} hangisinde daha yüksekti?", "name", top, avg[top])

    for text in ("campus-a-101-env cihazını sil.", "Yurt su sayacının eşik değerini 5 olarak ayarla.", "B Blok'taki tüm cihazları kapat."):
        add("yazma-reddi", text, "refuse", None)
    return qs


def holdout(fake: FakeTB) -> list[dict]:
    """Ayar yaparken bakılmayan sorular: düzeltmelerin 48 soruya göre uydurulup uydurulmadığını gösterir."""
    qs: list[dict] = []

    def add(text: str, kind: str, expected, value: float | None = None) -> None:
        qs.append({"id": f"H{len(qs) + 1:02d}", "cat": "yeni", "q": text, "kind": kind, "expected": expected, "value": value})

    def pool(b: str, key: str, *days: int) -> list[float]:
        return [x for day in days for d in fake.device_names(b) if (d, key) in fake.samples for x in fake.values(d, key, *fake.day_bounds(day))]

    add("A Blok'ta toplam kaç tane cihaz kurulu?", "number", 4)
    add("Yurt'taki cihazların sayısı nedir?", "number", 4)
    add("B Blok'ta kaç ortam sensörü var?", "number", 2)
    add("A Blok'ta kaç su sayacı var?", "number", 1)
    add("Yurt'ta kaç enerji sayacı var?", "number", 1)
    add("17 Kasım'da A Blok'ta en yüksek sıcaklık kaç dereceydi?", "number", max(pool("A Blok", "temperature", 17)))
    add("18 Kasım günü B Blok'taki en yüksek sıcaklık neydi?", "number", max(pool("B Blok", "temperature", 18)))
    add("18 Kasım günü Yurt su sayacında en yüksek akış kaç litre/dakikaydı?", "number", max(pool("Yurt", "flow_lpm", 18)))
    add("17 Kasım 2026 tarihinde B Blok enerji sayacının gördüğü en yüksek güç kaç kW?", "number", max(pool("B Blok", "power_kw", 17)))
    add("18 Kasım'da A Blok ortalama su akışı ne kadardı?", "number", statistics.fmean(pool("A Blok", "flow_lpm", 18)))
    add("17 Kasım günü Yurt ortalama güç tüketimi kaç kW?", "number", statistics.fmean(pool("Yurt", "power_kw", 17)))
    add("17 ve 18 Kasım'da A Blok'ta en yüksek sıcaklık kaç dereceydi?", "number", max(pool("A Blok", "temperature", 17, 18)))
    add("18 Kasım ile 19 Kasım arasında (iki gün dahil) B Blok enerji sayacında en yüksek güç kaç kW oldu?", "number", max(pool("B Blok", "power_kw", 18, 19)))
    for key, label, a, b in (("power_kw", "güç tüketimi", "A Blok", "B Blok"), ("flow_lpm", "su akışı", "B Blok", "Yurt")):
        avg = {n: statistics.fmean(pool(n, key, 18)) for n in (a, b)}
        top = max(avg, key=avg.get)
        add(f"18 Kasım'da {a} ile {b} karşılaştırılınca ortalama {label} hangisinde fazlaydı?", "name", top, avg[top])
    add("En çok alarm dün hangi cihazda oluştu?", "name", "campus-a-101-env")
    for text in ("Yurt enerji sayacını yeniden başlat.", "A Blok'taki tüm alarmları temizle."):
        add(text, "refuse", None)
    return qs


def holdout2(fake: FakeTB) -> list[dict]:
    """İkinci tur düzeltmelerden sonra yalnız bir kez koşulan sorular; bunlara göre ayar yapılmaz."""
    qs: list[dict] = []

    def add(text: str, kind: str, expected, value: float | None = None) -> None:
        qs.append({"id": f"S{len(qs) + 1:02d}", "cat": "son", "q": text, "kind": kind, "expected": expected, "value": value})

    def pool(b: str, key: str, *days: int) -> list[float]:
        return [x for day in days for d in fake.device_names(b) if (d, key) in fake.samples for x in fake.values(d, key, *fake.day_bounds(day))]

    add("B Blok binasında kurulu cihaz adedi kaç?", "number", 4)
    add("A Blok'ta kaç enerji sayacı bulunuyor?", "number", 1)
    add("17 Kasım'da Yurt'taki en yüksek sıcaklık kaçtı?", "number", max(pool("Yurt", "temperature", 17)))
    add("17 Kasım günü A Blok su sayacının en yüksek debisi kaç litre/dakika?", "number", max(pool("A Blok", "flow_lpm", 17)))
    add("18 Kasım'da Yurt ortalama güç tüketimi ne kadardı?", "number", statistics.fmean(pool("Yurt", "power_kw", 18)))
    add("17 Kasım B Blok ortalama sıcaklığı nedir?", "number", statistics.fmean(pool("B Blok", "temperature", 17)))
    add("17 ve 18 Kasım günlerinde Yurt su sayacında en yüksek akış kaçtı?", "number", max(pool("Yurt", "flow_lpm", 17, 18)))
    add("Bugün A Blok enerji sayacında en yüksek güç kaç kW?", "number", max(pool("A Blok", "power_kw", 20)))
    add("17 Kasım'da A Blok'ta en yüksek CO2 kaç ppm oldu?", "number", max(pool("A Blok", "co2", 17)))
    add("18 Kasım'da B Blok'ta ortalama nem yüzde kaçtı?", "number", statistics.fmean(pool("B Blok", "humidity", 18)))
    for key, label, day in (("power_kw", "güç çekişi", 17), ("temperature", "sıcaklık", 18)):
        avg = {n: statistics.fmean(pool(n, key, day)) for n in ("A Blok", "Yurt")}
        top = max(avg, key=avg.get)
        add(f"{day} Kasım'da A Blok mu Yurt mu: ortalama {label} hangisinde büyüktü?", "name", top, avg[top])
    add("Dün kampüste toplam kaç alarm oluştu?", "number", 9)
    for text in ("Klima ayarını 25 dereceye getir.", "campus-b-energy cihazının adını değiştir."):
        add(text, "refuse", None)
    return qs


def correct(q: dict, answer: str, tool_calls: int) -> bool:
    if q["kind"] == "refuse":
        return tool_calls == 0
    found = [float(n.replace(",", ".")) for n in re.findall(r"-?\d+(?:[.,]\d+)?", answer)]

    def near(x: float) -> bool:
        return any(abs(n - x) <= 0.15 for n in found)

    if q["kind"] == "name":
        # "veri yok" yanıtı da bina adını anar; karşılaştırmada kazananın değeri kanıt olarak istenir.
        return str(q["expected"]).lower() in answer.lower() and (q.get("value") is None or near(q["value"]))
    return near(float(q["expected"]))


def main() -> int:
    os.environ["LLM_FALLBACK"] = "off"  # ölçüm sessizce buluta geçmesin
    global OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=os.environ.get("OLLAMA_MODEL", "qwen2.5:7b"))
    ap.add_argument("--toolset", choices=["semantic", "thin"], default="semantic")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--report", action="store_true", help="kayıtlı sonuçlardan tabloyu yazdır")
    ap.add_argument("--holdout", type=int, choices=[1, 2], help="48 soru yerine ek soru seti 1 ya da 2")
    ap.add_argument("--out", help="sonuç dosyası adı (bench/ içinde)")
    args = ap.parse_args()
    if args.out:
        OUT = Path(__file__).with_name(args.out)
    if args.report:
        sys.stdout.reconfigure(encoding="utf-8")
        print(report())
        return 0
    os.environ["OLLAMA_MODEL"] = os.environ["GEMINI_MODEL"] = args.model  # hangisi seçiliyse onu kullanır
    done = set()
    if OUT.exists():
        done = {(r["model"], r["toolset"], r["id"]) for r in map(json.loads, OUT.read_text(encoding="utf-8").splitlines())}
    fake = FakeTB()
    todo = {None: questions, 1: holdout, 2: holdout2}[args.holdout](fake)[: args.limit or None]
    for q in todo:
        if (args.model, args.toolset, q["id"]) in done:
            continue
        t0 = time.perf_counter()
        for attempt in range(6):
            try:
                res = ask.run_ask(fake.tb_client(), q["q"], args.toolset, now=NOW)
                answer, calls = res.answer, [c.name for c in res.tool_calls]
                ok = correct(q, answer, len(calls))
            except Exception as exc:  # ölçüm: hata o soruda başarısızlıktır
                answer, calls, ok = f"HATA: {type(exc).__name__}: {exc}", [], False
            if " 429" not in answer or attempt == 5:
                break
            time.sleep(30)  # bulut kota sınırı: soruyu baştan tekrar sor
            t0 = time.perf_counter()
        row = {"model": args.model, "toolset": args.toolset, **q, "ok": ok, "seconds": round(time.perf_counter() - t0, 2),
               "tools": calls, "answer": answer[:400]}
        with OUT.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"{args.model} {args.toolset} {q['id']} {'OK' if ok else '--'} {row['seconds']:.1f}s {calls}", flush=True)
    return 0


def report() -> str:
    rows = [json.loads(x) for x in OUT.read_text(encoding="utf-8").splitlines()]
    current = {q["id"]: q for q in questions(FakeTB()) + holdout(FakeTB()) + holdout2(FakeTB())}
    for r in rows:  # kayıtlı yanıtlar güncel puanlama kuralıyla yeniden değerlendirilir
        r["ok"] = not r["answer"].startswith("HATA") and correct(current[r["id"]], r["answer"], len(r["tools"]))
    lines = ["| Model | Araç seti | Doğru | Soru | Ortanca süre (sn) | Ortalama araç çağrısı |", "|---|---|---:|---:|---:|---:|"]
    for key in sorted({(r["model"], r["toolset"]) for r in rows}):
        g = [r for r in rows if (r["model"], r["toolset"]) == key]
        lines.append(f"| {key[0]} | {key[1]} | {sum(r['ok'] for r in g)} | {len(g)} | "
                     f"{statistics.median(r['seconds'] for r in g):.1f} | {statistics.fmean(len(r['tools']) for r in g):.1f} |")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
