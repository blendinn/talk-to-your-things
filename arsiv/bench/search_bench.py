"""G2 ölçümü: 15 Türkçe arama cümlesi -> süzgeç (yerel model), doğruluk ve gecikme.

`tam` = süzgeç beklenenle aynı; `sonuç` = sahte kampüste aynı varlık kümesini döndürüyor.
Çalıştırma (WSL):  /opt/ttyt-api/venv/bin/python ttyt-api/bench/search_bench.py qwen2.5:3b qwen2.5:7b
"""
from __future__ import annotations

import json
import os
import statistics
import sys
import time
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[2] / "ttyt-api"
sys.path.insert(0, str(API_ROOT))

from app import llm, search  # noqa: E402
from app.tools.common import ToolContext, normalize  # noqa: E402
from tests.fake_tb import NOW, FakeTB  # noqa: E402

ENV, ENERGY, WATER = "campus-env-sensor", "campus-energy-meter", "campus-water-meter"
T = lambda key, op, value: [{"key": key, "op": op, "value": value}]  # noqa: E731

CASES: list[tuple[str, dict]] = [
    ("B Blok'taki sıcaklık sensörleri", {"parent": "B Blok", "profile": ENV}),
    ("A Blok enerji sayacı", {"parent": "A Blok", "profile": ENERGY}),
    ("Yurt'taki su sayaçları", {"parent": "Yurt", "profile": WATER}),
    ("tüm enerji sayaçları", {"profile": ENERGY}),
    ("bütün su sayaçlarını göster", {"profile": WATER}),
    ("tüm ortam sensörleri", {"profile": ENV}),
    ("binaları listele", {"entity_type": "ASSET"}),
    ("sıcaklığı 25 dereceden yüksek sensörler", {"profile": ENV, "telemetry": T("temperature", "gt", 25)}),
    ("CO2 değeri 600'ün üstünde olan A Blok sensörleri", {"parent": "A Blok", "profile": ENV, "telemetry": T("co2", "gt", 600)}),
    ("nemi 40'ın altında olan odalar", {"profile": ENV, "telemetry": T("humidity", "lt", 40)}),
    ("gücü 50 kW'tan fazla olan sayaçlar", {"profile": ENERGY, "telemetry": T("power_kw", "gt", 50)}),
    ("Yurt'ta su akışı 10 litreden az olan sayaç", {"parent": "Yurt", "profile": WATER, "telemetry": T("flow_lpm", "lt", 10)}),
    ("B Blok'ta son 1 saatte alarmı olan sıcaklık sensörleri", {"parent": "B Blok", "profile": ENV, "alarm": {"since_minutes": 60}}),
    ("şu an aktif alarmı olan cihazlar", {"alarm": {"active_only": True}}),
    ("adında 101 geçen cihazlar", {"name_contains": "101"}),
]


def canon(flt: search.SearchFilter) -> dict:
    d = flt.model_dump(exclude_defaults=True)
    for key in ("parent", "name_contains"):
        if d.get(key):
            d[key] = normalize(d[key])
    for c in d.get("telemetry", []):
        c["op"] = {"ge": "gt", "le": "lt"}.get(c["op"], c["op"])
    return d


def ids(flt: search.SearchFilter) -> set[str]:
    fake = FakeTB()
    return {h["name"] for h in search.run_filter(ToolContext(fake.tb_client(), now=NOW), flt)}


def run(model: str) -> dict:
    os.environ["OLLAMA_MODEL"] = model
    llm.chat([{"role": "user", "content": "merhaba"}])  # ısınma
    rows = []
    for query, expected in CASES:
        want = search.SearchFilter.model_validate(expected)
        t0 = time.perf_counter()
        try:
            got = search.build_filter(query)
            exact, same = canon(got) == canon(want), ids(got) == ids(want)
            shown = got.model_dump(exclude_defaults=True)
        except Exception as exc:  # ölçüm: her hata o soruda başarısızlıktır
            exact, same, shown = False, False, type(exc).__name__
        rows.append({"query": query, "exact": exact, "same_result": same, "seconds": round(time.perf_counter() - t0, 2), "filter": shown})
        print(f"{model:14} {'T' if exact else '-'}{'S' if same else '-'} {rows[-1]['seconds']:6.2f}  {query}  {'' if same else shown}", flush=True)
    return {
        "model": model,
        "exact": sum(r["exact"] for r in rows),
        "same_result": sum(r["same_result"] for r in rows),
        "p50_s": round(statistics.median(r["seconds"] for r in rows), 2),
        "max_s": max(r["seconds"] for r in rows),
        "rows": rows,
    }


def main() -> int:
    os.environ["LLM_FALLBACK"] = "off"  # ölçüm sessizce buluta geçmesin
    out = Path(__file__).with_name("arama-sonuclari.json")
    results = {r["model"]: r for r in (json.loads(out.read_text(encoding="utf-8")) if out.exists() else [])}
    for model in sys.argv[1:] or [llm.model_name("ollama")]:
        results[model] = run(model)
        out.write_text(json.dumps(list(results.values()), ensure_ascii=False, indent=1), encoding="utf-8")
    for r in results.values():
        print(f"ÖZET {r['model']}: tam {r['exact']}/{len(CASES)}, sonuç {r['same_result']}/{len(CASES)}, p50 {r['p50_s']} sn, en uzun {r['max_s']} sn")
    return 0


if __name__ == "__main__":
    sys.exit(main())
