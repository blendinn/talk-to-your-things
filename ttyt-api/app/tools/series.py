"""Zaman serisi çekme ortak mantığı (anlamsal ve ince `get_timeseries` aynı kuralı paylaşır).

Kural (yol haritası G1): `get_timeseries` en fazla 60 nokta döner ya da `agg` parametresi zorunludur.
- Toplama (`agg`) verilirse kova genişliği en fazla 60 nokta dönecek biçimde ayarlanır.
- `agg` verilmezse ve aralıktaki ham örnek sayısı 60'ı aşarsa `ToolError` ile `agg` zorunlu tutulur
  (böylece uzun aralıklarda sessiz veri kırpması nedeniyle yanlış min/max/ortalama hesaplanması önlenir).
"""
from __future__ import annotations

import math
from typing import Any

from ..timeparse import TimeRange, iso_local
from .common import MAX_POINTS, Ent, ToolContext, ToolError, ToolResult, clean

AGGS = ("MIN", "MAX", "AVG", "SUM", "COUNT")
UNITS = {
    "temperature": "°C",
    "humidity": "%",
    "co2": "ppm",
    "occupancy": "kişi",
    "power_kw": "kW",
    "energy_kwh": "kWh",
    "flow_lpm": "L/dk",
    "volume_m3": "m³",
}


def series_result(
    ctx: ToolContext,
    ent: Ent,
    key: str,
    rng: TimeRange,
    agg: str | None,
    interval_minutes: int | None,
) -> ToolResult:
    agg_u = (agg or "").upper() or None
    if agg_u is not None and agg_u not in AGGS:
        raise ToolError(f"agg geçersiz: {agg!r} (MIN, MAX, AVG, SUM, COUNT)")
    key = key.strip()
    if not key:
        raise ToolError("key boş olamaz")
    if agg_u:
        min_iv = max(1, math.ceil(rng.span_ms / MAX_POINTS))
        interval = max(min_iv, (interval_minutes or 0) * 60_000)
        raw = ctx.ts_values(ent.type, ent.id, [key], rng, agg=agg_u, interval_ms=interval, limit=MAX_POINTS * 2)
        pts = raw.get(key, [])[:MAX_POINTS]
        mode: dict[str, Any] = {"agg": agg_u, "interval_minutes": round(interval / 60_000, 1)}
    else:
        raw = ctx.ts_values(ent.type, ent.id, [key], rng, agg="NONE", limit=MAX_POINTS + 1, order="DESC")
        pts = sorted(raw.get(key, []))
        if len(pts) > MAX_POINTS:
            raise ToolError(
                f"Bu zaman aralığında {MAX_POINTS} noktadan fazla ham veri var; "
                "tüm aralığı en fazla 60 noktada özetlemek için 'agg' parametresi (AVG, MAX, MIN, SUM, COUNT) zorunludur."
            )
        mode = {"agg": "NONE"}
    values = [v for _, v in pts]
    unit = UNITS.get(key, "")
    data: dict[str, Any] = {
        "entity": clean(ent.name),
        "entity_id": ent.id,
        "key": clean(key, 40),
        "unit": unit,
        "range": rng.as_dict(),
        **mode,
        "count": len(pts),
        "points": [{"t": iso_local(t), "v": round(v, 3)} for t, v in pts],
    }
    if values:
        data["summary"] = {
            "min": round(min(values), 3),
            "max": round(max(values), 3),
            "mean": round(sum(values) / len(values), 3),
            "last": round(values[-1], 3),
        }
    else:
        data["note"] = "bu aralıkta veri yok"
    chart = (
        {
            "type": "line",
            "title": f"{clean(ent.name, 40)} · {clean(key, 30)}",
            "unit": unit,
            "series": [{"name": clean(key, 30), "points": [[t, round(v, 3)] for t, v in pts]}],
        }
        if pts
        else None
    )
    return ToolResult(data, chart)
