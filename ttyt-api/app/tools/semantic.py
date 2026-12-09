"""Ana araç seti: iri ANLAMSAL araçlar (RQ2'nin "semantic" kolu).

Altı araç: `resolve_scope_devices`, `rank_alarms`, `aggregate_telemetry`, `explain_anomaly_alarms`,
`compare_entities`, `get_timeseries`. Hepsi SALT OKUNURDUR. Toplama, sıralama ve zaman hesabı burada
Python'da yapılır; model yalnızca hangi aracı hangi argümanlarla çağıracağına karar verir.
Cihaz adları ve alarm metinleri `clean()` ile temizlenip modele güvenilmeyen veri olarak döner.
"""
from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Literal, TypeVar

from pydantic import Field, model_validator

from ..timeparse import TimeRange, iso_local
from .common import (
    ArgsBase,
    Ent,
    MAX_POINTS,
    Scope,
    TbError,
    TimeArgs,
    Tool,
    ToolContext,
    ToolError,
    ToolResult,
    clean,
)
from .series import AGGS, UNITS, series_result

KEYS = Literal["temperature", "humidity", "co2", "occupancy", "power_kw", "energy_kwh", "flow_lpm", "volume_m3"]
AGG_T = Literal["MAX", "MIN", "AVG", "SUM", "COUNT"]
KEY_DOC = (
    "power_kw = anlık güç (kW; 'ortalama/en yüksek güç', 'ne kadar enerji çekti'); energy_kwh = artan sayaç toplamı, "
    "ortalaması anlamsızdır, yalnız sayaç okuması istenirse; flow_lpm = anlık su debisi; volume_m3 = artan su sayacı."
)
MAX_RANKING = 10
T = TypeVar("T")
R = TypeVar("R")


def pmap(fn: Callable[[T], R], items: list[T], workers: int = 6) -> list[R]:
    """Sırayı koruyan küçük paralel eşleme (ThingsBoard çağrıları G/Ç bağımlıdır)."""
    if len(items) <= 1:
        return [fn(i) for i in items]
    with ThreadPoolExecutor(max_workers=min(workers, len(items))) as pool:
        return list(pool.map(fn, items))


def _safe_alarms(ctx: ToolContext, dev: Ent, rng: TimeRange, **kw: Any) -> list[dict[str, Any]]:
    """Tek cihazın alarmları. Erişim yoksa (403/404) o cihaz sessizce atlanır; 401 yukarı fırlar."""
    try:
        return ctx.alarms(dev.type, dev.id, rng, **kw)
    except TbError as exc:
        if exc.status in (403, 404):
            return []
        raise


def _safe_agg(ctx: ToolContext, dev: Ent, key: str, agg: str, rng: TimeRange) -> tuple[float | None, int]:
    try:
        return ctx.agg_value(dev, key, agg, rng)
    except TbError as exc:
        if exc.status in (403, 404):
            return None, 0
        raise


# ------------------------------------------------------------------ 1) resolve_scope_devices
class ResolveArgs(ArgsBase):
    scope: str | None = Field(default=None, description="Bina ya da cihaz adı ('A Blok', 'Yurt'); boşsa tüm kampüs.")
    device_type: str | None = Field(default=None, description="Yalnız kullanıcı tür söylediyse ver: 'env', 'energy', 'water'. 'Kaç cihaz var' sorusunda boş bırak.")


def _resolve(ctx: ToolContext, a: ResolveArgs) -> ToolResult:
    sc = ctx.resolve_scope(a.scope, a.device_type)
    shown = sc.devices[:100]
    return ToolResult(
        {
            "scope": clean(sc.label),
            "scope_kind": sc.kind,
            "count": len(sc.devices),
            "devices": [{"name": clean(d.name), "building": clean(sc.building(d), 40), "profile": clean(d.profile, 40)} for d in shown],
            "truncated": len(sc.devices) > len(shown),
        }
    )


# ------------------------------------------------------------------ 2) rank_alarms
class RankAlarmsArgs(TimeArgs):
    scope: str | None = Field(default=None, description="Bina ya da cihaz adı; boşsa tüm kampüs.")
    status: Literal["any", "active", "cleared"] = Field(default="any", description="Yalnız kullanıcı aktif/kapanmış diye sorduysa değiştir.")
    severity: Literal["CRITICAL", "MAJOR", "MINOR", "WARNING", "INDETERMINATE"] | None = None
    group_by: Literal["device", "building", "type"] = "device"
    top_n: int = Field(default=5, ge=1, le=MAX_RANKING)


def _rank_alarms(ctx: ToolContext, a: RankAlarmsArgs) -> ToolResult:
    rng = ctx.range(a.period, a.start, a.end)
    sc = ctx.resolve_scope(a.scope)
    sev = [a.severity] if a.severity else None
    per_dev = pmap(lambda d: (d, _safe_alarms(ctx, d, rng, status=a.status, severities=sev)), sc.devices)
    counts: dict[str, int] = {}
    total, capped = 0, False
    for dev, alarms in per_dev:
        bname = sc.building(dev)
        if a.group_by == "building" and bname == "-":
            continue
        capped = capped or len(alarms) >= 100
        for al in alarms:
            total += 1
            if a.group_by == "device":
                g = dev.name
            elif a.group_by == "building":
                g = bname
            else:
                g = str(al.get("type", "?"))
            counts[g] = counts.get(g, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[: a.top_n]
    ranking = [{"name": clean(k), "alarm_count": v} for k, v in ranked]
    data = {
        "scope": clean(sc.label),
        "range": rng.as_dict(),
        "status": a.status,
        "group_by": a.group_by,
        "total_alarms": total,
        "ranking": ranking,
    }
    if capped:
        data["note"] = "bazı cihazlarda sayım 100 ile sınırlandı (en az bu kadar alarm var)"
    if not ranking:
        data["note"] = "bu kapsamda ve aralıkta alarm yok"
    chart = (
        {"type": "bar", "title": f"Alarm sayısı ({a.group_by})", "unit": "adet",
         "items": [{"label": r["name"], "value": r["alarm_count"]} for r in ranking]}
        if ranking else None
    )
    return ToolResult(data, chart)


# ------------------------------------------------------------------ 3) aggregate_telemetry
class AggregateArgs(TimeArgs):
    scope: str | None = Field(default=None, description="Bina ya da cihaz adı ('A Blok'); boşsa tüm kampüs.")
    key: KEYS = Field(description=KEY_DOC)
    agg: AGG_T
    device_type: str | None = Field(default=None, description="Yalnız kullanıcı tür söylediyse ver: 'env', 'energy' ya da 'water'.")

    @model_validator(mode="before")
    @classmethod
    def _key_from_type(cls, data: Any) -> Any:
        # shortcut: yalnız sayaçlarda tek anlamlı anahtar var; SUM için tahmin yapılmaz
        if isinstance(data, dict) and not data.get("key") and data.get("agg") in ("AVG", "MAX", "MIN"):
            key = {"energy": "power_kw", "water": "flow_lpm"}.get(str(data.get("device_type")))
            if key:
                return {**data, "key": key}
        return data


def _aggregate_devices(
    ctx: ToolContext, devices: list[Ent], key: str, agg: str, rng: TimeRange, sc: Scope
) -> dict[str, Any]:
    """Cihaz bazında değer hesabı + kapsam geneli. Kazanan/sıralama deterministiktir (ad ikincil anahtar)."""
    rows = pmap(lambda d: (d, *_safe_agg(ctx, d, key, agg, rng)), devices)
    have = [(d, v, n) for d, v, n in rows if v is not None]
    out: dict[str, Any] = {"devices_in_scope": len(devices), "devices_with_data": len(have)}
    if not have:
        out["value"] = None
        out["note"] = "bu aralıkta ve anahtarda veri yok"
        out["ranking"] = []
        return out
    if agg == "MAX":
        value = max(v for _, v, _ in have)
    elif agg == "MIN":
        value = min(v for _, v, _ in have)
    elif agg == "AVG":
        den = sum(n for _, _, n in have)
        value = sum(v * n for _, v, n in have) / den if den else sum(v for _, v, _ in have) / len(have)
    else:  # SUM, COUNT
        value = sum(v for _, v, _ in have)
    out["value"] = round(value, 3)
    reverse = agg != "MIN"
    ordered = sorted(have, key=lambda r: (-r[1] if reverse else r[1], r[0].name))
    out["ranking"] = [
        {"device": clean(d.name), "building": clean(sc.building(d), 40), "value": round(v, 3)}
        for d, v, _ in ordered[:MAX_RANKING]
    ]
    if agg in ("MAX", "MIN"):
        best = ordered[0][0]
        out["device"] = clean(best.name)
        out["building"] = clean(sc.building(best), 40)
    return out


def _aggregate(ctx: ToolContext, a: AggregateArgs) -> ToolResult:
    rng = ctx.range(a.period, a.start, a.end)
    sc = ctx.resolve_scope(a.scope, a.device_type)
    res = _aggregate_devices(ctx, sc.devices, a.key, a.agg, rng, sc)
    data = {"scope": clean(sc.label), "key": a.key, "unit": UNITS.get(a.key, ""), "agg": a.agg, "range": rng.as_dict(), **res}
    chart = (
        {"type": "bar", "title": f"{a.agg} {a.key} · {clean(sc.label, 30)} ({rng.label})", "unit": UNITS.get(a.key, ""),
         "items": [{"label": r["device"], "value": r["value"]} for r in res["ranking"]]}
        if res.get("ranking") else None
    )
    return ToolResult(data, chart)


# ------------------------------------------------------------------ 4) explain_anomaly_alarms
class ExplainArgs(TimeArgs):
    scope: str | None = Field(default=None, description="Bina ya da cihaz adı; boşsa tüm kampüs.")
    metric: Literal["temperature", "power_kw", "flow_lpm"] | None = None
    top_n: int = Field(default=3, ge=1, le=5)


_K1_BY_TYPE = (  # alarm türünde geçen sözcük -> (değer anahtarı, K1 çıktı öneki)
    ("temperature", ("temperature", "k1_temp_")),
    ("power", ("power_kw", "k1_pwr_")),
    ("water", ("flow_lpm", "k1_flow_")),
    ("flow", ("flow_lpm", "k1_flow_")),
)
_RULE_BITS = ((1, "nokta sıçraması (z-skor eşiği)"), (2, "ardışık sapma serisi"), (4, "CUSUM yavaş kayma"), (8, "donma (sabit değer)"))


def _k1_keys(alarm_type: str) -> tuple[str, str] | None:
    t = alarm_type.lower()
    if "k1" not in t and "anomal" not in t:
        return None
    for word, keys in _K1_BY_TYPE:
        if word in t:
            return keys
    return None


def _num(v: float | None, nd: int = 3) -> float | None:
    return None if v is None else round(v, nd)


def _explain_one(ctx: ToolContext, dev: Ent, al: dict[str, Any], sc: Scope) -> tuple[dict[str, Any], dict[str, Any] | None]:
    start = int(al.get("startTs") or al.get("createdTime") or 0)
    clear = int(al.get("clearTs") or 0)
    atype = str(al.get("type", ""))
    info: dict[str, Any] = {
        "device": clean(dev.name),
        "building": clean(sc.building(dev), 40),
        "alarm_type": clean(atype),
        "severity": clean(al.get("severity", "?"), 20),
        "status": clean(al.get("status", "?"), 24),
        "started": iso_local(start),
    }
    if clear > start:
        info["cleared"] = iso_local(clear)
    keys = _k1_keys(atype)
    if keys is None:
        info["note"] = "bu alarm K1 anomali alarmı değil; kök neden ayrıntısı yok"
        return info, None
    vkey, pre = keys
    max_end = start + 24 * 3_600_000
    end = min(clear, max_end) if clear > start else start + 6 * 3_600_000
    rng = TimeRange(start - 20 * 60_000, end + 10 * 60_000, "alarm penceresi")
    names = [vkey, pre + "zscore", pre + "anomaly", pre + "rule", pre + "baseline", pre + "sigma"]
    try:
        raw = ctx.ts_values(dev.type, dev.id, names, rng, limit=300)
    except TbError as exc:
        if exc.status in (403, 404):
            info["note"] = "bu cihazın telemetrisine erişim yok"
            return info, None
        raise
    series = {k: dict(raw.get(k, [])) for k in names}
    zs = series[pre + "zscore"]
    if not zs:
        info["note"] = "K1 çıktıları (z-skor) bu pencerede bulunamadı"
        return info, None
    # Alarmın kendi ardışık K1 bayrak öbeğini (t >= start) ayıkla; backfill clearTs sonraki günlere taşsa bile karışmasın.
    after_start = [t for t in sorted(series[pre + "anomaly"]) if t >= start]
    contiguous: list[int] = []
    for t in after_start:
        if series[pre + "anomaly"].get(t, 0.0) >= 0.5:
            contiguous.append(t)
        elif contiguous:
            break
    flagged = contiguous or [t for t, f in sorted(series[pre + "anomaly"].items()) if f >= 0.5]
    pool = flagged or list(zs)
    peak_t = max(pool, key=lambda t: (abs(zs.get(t, 0.0)), -t))
    rule_mask = 0
    for t in flagged:
        rule_mask |= int(series[pre + "rule"].get(t, 0))
    value, base, sigma = series[vkey].get(peak_t), series[pre + "baseline"].get(peak_t), series[pre + "sigma"].get(peak_t)
    info["cause"] = {
        "metric": vkey,
        "unit": UNITS.get(vkey, ""),
        "peak_time": iso_local(peak_t),
        "peak_zscore": _num(zs.get(peak_t)),
        "value_at_peak": _num(value),
        "baseline_at_peak": _num(base),
        "deviation": _num(value - base) if value is not None and base is not None else None,
        "sigma": _num(sigma),
        "rules_triggered": [name for bit, name in _RULE_BITS if rule_mask & bit] or ["belirsiz"],
        "flagged_samples": len(flagged),
        "flagged_span_min": round((max(flagged) - min(flagged)) / 60_000) if flagged else 0,
    }
    chart = None
    if series[vkey]:
        chart_end = (max(flagged) if flagged else peak_t) + 30 * 60_000
        ts_sorted = [t for t in sorted(series[vkey]) if t <= chart_end][-MAX_POINTS:]
        s = [{"name": vkey, "points": [[t, round(series[vkey][t], 3)] for t in ts_sorted]}]
        if series[pre + "baseline"]:
            b_pts = [[t, round(series[pre + "baseline"][t], 3)] for t in ts_sorted if t in series[pre + "baseline"]]
            if b_pts:
                s.append({"name": "taban çizgisi", "points": b_pts})
        chart = {"type": "line", "title": f"{clean(dev.name, 40)} · {vkey} (alarm penceresi)", "unit": UNITS.get(vkey, ""), "series": s}
    return info, chart


def _explain(ctx: ToolContext, a: ExplainArgs) -> ToolResult:
    rng = ctx.range(a.period or ("last_7d" if not (a.start or a.end) else None), a.start, a.end)
    sc = ctx.resolve_scope(a.scope)
    per_dev = pmap(lambda d: (d, _safe_alarms(ctx, d, rng, limit=100)), sc.devices)
    found: list[tuple[Ent, dict[str, Any]]] = []
    for dev, alarms in per_dev:
        for al in alarms:
            keys = _k1_keys(str(al.get("type", "")))
            if keys is None or (a.metric and keys[0] != a.metric):
                continue
            found.append((dev, al))
    found.sort(key=lambda r: (-int(r[1].get("startTs") or r[1].get("createdTime") or 0), r[0].name))
    top = found[: a.top_n]
    explained = [_explain_one(ctx, d, al, sc) for d, al in top]
    data: dict[str, Any] = {
        "scope": clean(sc.label),
        "range": rng.as_dict(),
        "anomaly_alarm_count": len(found),
        "alarms": [e[0] for e in explained],
    }
    if not found:
        data["note"] = "bu kapsamda ve aralıkta K1 anomali alarmı yok"
    chart = next((c for _, c in explained if c), None)
    return ToolResult(data, chart)


# ------------------------------------------------------------------ 5) compare_entities
class CompareArgs(TimeArgs):
    entities: list[str] = Field(min_length=2, max_length=5, description="Karşılaştırılacak bina ya da cihaz adları (2-5).")
    key: KEYS = Field(description=KEY_DOC)
    agg: AGG_T = "AVG"


def _compare(ctx: ToolContext, a: CompareArgs) -> ToolResult:
    rng = ctx.range(a.period, a.start, a.end)
    rows: list[dict[str, Any]] = []
    for name in a.entities:
        sc = ctx.resolve_scope(name)
        res = _aggregate_devices(ctx, sc.devices, a.key, a.agg, rng, sc)
        rows.append({"entity": clean(sc.label), "devices_with_data": res["devices_with_data"], "value": res.get("value")})
    valued = [r for r in rows if r["value"] is not None]
    data: dict[str, Any] = {"key": a.key, "unit": UNITS.get(a.key, ""), "agg": a.agg, "range": rng.as_dict(), "entities": rows}
    if len(valued) >= 2:
        hi = max(valued, key=lambda r: (r["value"], r["entity"]))
        lo = min(valued, key=lambda r: (r["value"], r["entity"]))
        data["highest"], data["lowest"] = hi["entity"], lo["entity"]
        data["difference"] = round(hi["value"] - lo["value"], 3)
    else:
        data["note"] = "karşılaştırma için en az iki varlıkta veri gerekir"
    chart = (
        {"type": "bar", "title": f"{a.agg} {a.key} ({rng.label})", "unit": UNITS.get(a.key, ""),
         "items": [{"label": r["entity"], "value": r["value"]} for r in valued]}
        if valued else None
    )
    return ToolResult(data, chart)


# ------------------------------------------------------------------ 6) get_timeseries
class TimeseriesArgs(TimeArgs):
    device: str = Field(description="Tek cihaz adı, ör. 'campus-a-101-env'.")
    key: KEYS = Field(description=KEY_DOC)
    agg: Literal["MIN", "MAX", "AVG", "SUM", "COUNT"] | None = Field(
        default=None,
        description="60'tan fazla ham örnek olan aralıklarda ZORUNLUDUR (ör. AVG, MAX).",
    )
    interval_minutes: int | None = Field(default=None, ge=1, le=10_080)


def _timeseries(ctx: ToolContext, a: TimeseriesArgs) -> ToolResult:
    rng = ctx.range(a.period or ("last_24h" if not (a.start or a.end) else None), a.start, a.end)
    sc = ctx.resolve_scope(a.device)
    if sc.kind != "device":
        raise ToolError(f"{clean(a.device, 40)!r} bir cihaz adı değil (bina/kapsam). Önce resolve_scope_devices ile cihaz adını bulun.")
    if len(sc.devices) != 1:
        names = ", ".join(clean(d.name, 40) for d in sc.devices[:8])
        raise ToolError(f"cihaz adı belirsiz ({len(sc.devices)} eşleşme: {names}). Tam adı verin.")
    try:
        return series_result(ctx, sc.devices[0], a.key, rng, a.agg, a.interval_minutes)
    except TbError as exc:
        if exc.status in (403, 404):
            raise ToolError("bu cihazın telemetrisine erişim yok") from None
        raise


SEMANTIC_TOOLS: list[Tool] = [
    Tool(
        "resolve_scope_devices",
        "Bina ('A Blok', 'B Blok', 'Yurt') veya kampüsteki cihazları listeler.",
        ResolveArgs, _resolve,
    ),
    Tool(
        "rank_alarms",
        "Alarmları cihaz, bina veya türe göre sayıp sıralar.",
        RankAlarmsArgs, _rank_alarms,
    ),
    Tool(
        "aggregate_telemetry",
        "Kapsamdaki telemetrinin MAX/MIN/AVG/SUM/COUNT değerini ve kazanan cihazı bulur.",
        AggregateArgs, _aggregate,
    ),
    Tool(
        "explain_anomaly_alarms",
        "K1 anomali alarmlarının kök nedenini (tepe z-skor, kural, taban sapması) açıklar.",
        ExplainArgs, _explain,
    ),
    Tool(
        "compare_entities",
        "2-5 bina ya da cihazı aynı telemetri ve toplamada karşılaştırır.",
        CompareArgs, _compare,
    ),
    Tool(
        "get_timeseries",
        "Tek cihazın zaman serisini getirir (en fazla 60 nokta; >60 örnekte agg zorunludur).",
        TimeseriesArgs, _timeseries,
    ),
]

__all__ = ["SEMANTIC_TOOLS", "AGGS", "UNITS", "pmap"]
