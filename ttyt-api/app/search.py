"""G2: AI arama (`POST /ai/search {query}`).

Model yalnızca kısıtlı bir süzgeç üretir (ham ThingsBoard sorgusu yazmaz). Süzgeç `search_schema.json`
ile aynı Pydantic modelinden doğrulanır; geçersizse ThingsBoard'a hiçbir sorgu gönderilmez.
Süzgeç, kullanıcının JWT'siyle salt okunur çalıştırılır; görünmeyen varlıklar sonuçta çıkmaz.
"""
from __future__ import annotations

import json
import operator
import re
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from . import llm
from .tb_client import TbClient, TbError
from .timeparse import TimeRange, resolve_range, to_ms
from .tools.common import MAX_DEVICES, Ent, ToolContext, ToolError, clean, normalize

SCHEMA_PATH = Path(__file__).with_name("search_schema.json")
MAX_RESULTS = 50
_OPS = {"gt": operator.gt, "ge": operator.ge, "lt": operator.lt, "le": operator.le, "eq": operator.eq}
_KEY = r"^[A-Za-z0-9_.-]{1,64}$"


class Condition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=_KEY)
    op: Literal["gt", "ge", "lt", "le", "eq"]
    value: float | str


class AlarmCondition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    since_minutes: int = Field(default=1440, ge=1, le=525_600)
    active_only: bool = False


class SearchFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entity_type: Literal["DEVICE", "ASSET"] = "DEVICE"
    profile: str | None = Field(default=None, max_length=80)
    name_contains: str | None = Field(default=None, max_length=80)
    parent: str | None = Field(default=None, max_length=80)
    telemetry: list[Condition] = Field(default_factory=list, max_length=4)
    attributes: list[Condition] = Field(default_factory=list, max_length=4)
    alarm: AlarmCondition | None = None


class FilterError(Exception):
    """Model geçerli bir süzgeç üretemedi (HTTP 422)."""


def _prompt() -> str:
    return (
        "Kullanıcının arama cümlesini YALNIZCA aşağıdaki JSON şemasına uyan bir süzgece çevir. "
        "Açıklama yazma, `search` aracını çağır. Şemada olmayan alan ekleme.\n"
        "Profiller: campus-env-sensor (sıcaklık, nem, CO2, doluluk: temperature, humidity, co2, occupancy), "
        "campus-energy-meter (power_kw, energy_kwh), campus-water-meter (flow_lpm, volume_m3). "
        "Binalar: 'A Blok', 'B Blok', 'Yurt' (parent alanı).\n"
        "Kurallar: bina adı YALNIZCA parent alanına yazılır. 'Sıcaklık sensörü' yalnızca profile=campus-env-sensor demektir. "
        "telemetry koşulu yalnızca cümlede sayısal karşılaştırma varsa eklenir; attributes yalnızca 'öznitelik' istenirse eklenir.\n"
        "Örnek: \"B Blok'taki sıcaklık sensörleri\" -> {\"parent\": \"B Blok\", \"profile\": \"campus-env-sensor\"}\n"
        f"Şema: {SCHEMA_PATH.read_text(encoding='utf-8')}"
    )


def build_filter(query: str, chat_fn: Callable[..., llm.LlmReply] | None = None) -> SearchFilter:
    tool = {"type": "function", "function": {"name": "search", "description": "Varlık arama süzgeci", "parameters": SearchFilter.model_json_schema()}}
    reply = (chat_fn or llm.chat)([{"role": "system", "content": _prompt()}, {"role": "user", "content": query}], [tool])
    if reply.tool_calls:
        raw: Any = reply.tool_calls[0].arguments
    else:  # araç çağırmayan küçük modeller: metindeki ilk JSON nesnesi
        m = re.search(r"\{.*\}", reply.content, re.S)
        try:
            raw = json.loads(m.group(0)) if m else None
        except ValueError:
            raw = None
    try:
        return SearchFilter.model_validate(raw)
    except ValueError:
        raise FilterError("Model geçerli bir arama süzgeci üretemedi; sorguyu daha açık yazın.") from None


def _match(cond: Condition, actual: Any) -> bool:
    if actual is None:
        return False
    if isinstance(cond.value, str):
        return cond.op == "eq" and normalize(str(actual)) == normalize(cond.value)
    try:
        return _OPS[cond.op](float(actual), cond.value)
    except (TypeError, ValueError):
        return False


def _check(ctx: ToolContext, ent: Ent, flt: SearchFilter) -> list[str] | None:
    """Varlık tüm koşulları sağlıyorsa gerekçeleri, yoksa None döndürür."""
    why: list[str] = []
    if flt.telemetry:
        year = resolve_range("last_365d", now=ctx.now)
        for c in flt.telemetry:
            pts = ctx.ts_values(ent.type, ent.id, [c.key], year, limit=1, order="DESC").get(c.key)
            actual = pts[-1][1] if pts else None
            if not _match(c, actual):
                return None
            why.append(f"son {c.key} = {actual:g}")
    if flt.attributes:
        keys = ",".join(c.key for c in flt.attributes)
        rows = ctx.tb.get(f"/api/plugins/telemetry/{ent.type}/{ent.id}/values/attributes", {"keys": keys}) or []
        found = {r.get("key"): r.get("value") for r in rows}
        for c in flt.attributes:
            if not _match(c, found.get(c.key)):
                return None
            why.append(f"{c.key} = {clean(found[c.key], 40)}")
    if flt.alarm:
        end = to_ms(ctx.now)
        start = to_ms(ctx.now - timedelta(minutes=flt.alarm.since_minutes))
        status = "active" if flt.alarm.active_only else "any"
        alarms = ctx.alarms(ent.type, ent.id, TimeRange(start, end, "arama"), status=status)
        if not alarms:
            return None
        why.append(f"{len(alarms)} alarm ({clean(alarms[0].get('type', ''), 40)})")
    return why


def run_filter(ctx: ToolContext, flt: SearchFilter) -> list[dict[str, str]]:
    if flt.parent:
        asset = ctx._match_one(normalize(flt.parent), ctx.assets())
        if asset is None:
            return []
        if flt.entity_type == "DEVICE":
            candidates = ctx.descendants(asset)
        else:
            candidates = [c for c in ctx.children(asset) if c.type == "ASSET"]
    else:
        candidates = ctx.devices() if flt.entity_type == "DEVICE" else ctx.assets()
    if flt.profile:
        candidates = [e for e in candidates if normalize(flt.profile) in normalize(e.profile)]
    if flt.name_contains:
        candidates = [e for e in candidates if normalize(flt.name_contains) in normalize(e.name)]
    # shortcut: koşullar varlık başına ayrı istekle denetlenir; 500 varlığı aşarsa entitiesQuery keyFilters'a geç.
    needs_reads = flt.telemetry or flt.attributes or flt.alarm
    if needs_reads and len(candidates) > MAX_DEVICES:
        raise ToolError(f"arama çok geniş ({len(candidates)} varlık); bina ya da profil belirtin")

    buildings = ctx.building_of()
    base_why = ", ".join(filter(None, [clean(flt.profile or "", 40), clean(flt.parent or "", 40)]))
    results: list[dict[str, str]] = []
    for ent in candidates:
        try:
            why = _check(ctx, ent, flt)
        except TbError as exc:
            if exc.status in (403, 404):
                continue
            raise
        if why is None:
            continue
        if ent.id in buildings and not flt.parent:
            why.insert(0, clean(buildings[ent.id], 40))
        results.append(
            {
                "entity_type": ent.type,
                "id": ent.id,
                "name": clean(ent.name, 120),
                "why": "; ".join(filter(None, [base_why, *why])) or "ad eşleşmesi",
                "link": f"/entities/{'devices' if ent.type == 'DEVICE' else 'assets'}/{ent.id}",
            }
        )
        if len(results) >= MAX_RESULTS:
            break
    return results


def search(tb: TbClient, query: str, *, chat_fn: Callable[..., llm.LlmReply] | None = None, now=None) -> list[dict[str, str]]:
    flt = build_filter(query, chat_fn)
    return run_filter(ToolContext(tb, now=now), flt)
