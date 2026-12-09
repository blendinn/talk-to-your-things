"""G2: AI arama (`POST /ai/search {query}`).

Model yalnızca kısıtlı bir süzgeç üretir (ham ThingsBoard sorgusu yazmaz). Süzgeç `search_schema.json`
ile aynı Pydantic modelinden doğrulanır; geçersizse ThingsBoard'a hiçbir sorgu gönderilmez.
Süzgeç, kullanıcının JWT'siyle salt okunur çalıştırılır; görünmeyen varlıklar sonuçta çıkmaz.

Bulanık eşleşme (isteğe bağlı, `TTYT_SEARCH_FUZZY=1`): `parent` ya da `name_contains` hiçbir varlığa uymazsa
(yazım hatası, eş anlamlı), en yakın ada eşlenir. Benzerlik = max(gömme kosinüsü, karakter benzerliği); gömme
Ollama modeliyle (`TTYT_EMBED_MODEL`, varsayılan bge-m3). Bina eşleşmesi tek ve açık olmalı: en iyi aday ikinciden
en az FUZZY_MARGIN önde değilse ("C Blok" -> A/B Blok gibi) eşleşme yapılmaz. Gömme işlemcide çalışır (`num_gpu: 0`): sohbet modeliyle ekran kartı belleği için yarışmaz.
Vektörler süreç belleğinde ad başına önbelleklenir.
"""
from __future__ import annotations

import difflib
import json
import math
import operator
import os
import re
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any, Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field

from . import llm
from .tb_client import TbClient, TbError
from .timeparse import TimeRange, resolve_range, to_ms
from .tools.common import MAX_DEVICES, Ent, ToolContext, ToolError, clean, normalize

SCHEMA_PATH = Path(__file__).with_name("search_schema.json")
MAX_RESULTS = 50
_OPS = {"gt": operator.gt, "ge": operator.ge, "lt": operator.lt, "le": operator.le, "eq": operator.eq}
_KEY = r"^[A-Za-z0-9_.-]{1,64}$"
FUZZY_MIN_SIM = 0.6
FUZZY_MARGIN = 0.1
_EMBED_CACHE: dict[str, list[float]] = {}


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


# ------------------------------------------------------------------ bulanık eşleşme (bayrakla)
def fuzzy_enabled() -> bool:
    return os.environ.get("TTYT_SEARCH_FUZZY", "").strip().lower() in ("1", "true", "yes", "on")


def embed(texts: list[str]) -> list[list[float]]:
    """Ollama `/api/embed` (işlemcide). Hata: llm.LlmError."""
    base = os.environ.get("OLLAMA_BASE_URL", llm.DEFAULT_OLLAMA_URL).rstrip("/").removesuffix("/v1")
    body = {"model": os.environ.get("TTYT_EMBED_MODEL", "bge-m3"), "input": texts, "options": {"num_gpu": 0}}
    try:
        resp = httpx.post(f"{base}/api/embed", json=body, timeout=60)
        resp.raise_for_status()
        return resp.json()["embeddings"]
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        raise llm.LlmError(f"gömme modeli yanıt vermedi: {type(exc).__name__}") from None


def _cos(a: list[float], b: list[float]) -> float:
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else 0.0


def nearest(want: str, candidates: list[Ent]) -> list[tuple[Ent, float]]:
    """Benzerliği FUZZY_MIN_SIM üstünde ve en iyiden en çok FUZZY_MARGIN geride olan adaylar, en iyi önce.
    Gömme modeli yanıt vermezse yalnızca karakter benzerliği kullanılır."""
    names = sorted({c.name for c in candidates if c.name not in _EMBED_CACHE})
    try:
        if names:
            _EMBED_CACHE.update(zip(names, embed(names)))
        q: list[float] | None = embed([want])[0]
    except llm.LlmError:
        q = None
    w = normalize(want)

    def score(c: Ent) -> float:
        char = difflib.SequenceMatcher(None, w, normalize(c.name)).ratio()
        return max(char, _cos(q, _EMBED_CACHE[c.name])) if q is not None and c.name in _EMBED_CACHE else char

    scored = sorted(((c, score(c)) for c in candidates), key=lambda x: -x[1])
    if not scored or scored[0][1] < FUZZY_MIN_SIM:
        return []
    return [(c, s) for c, s in scored if s >= max(FUZZY_MIN_SIM, scored[0][1] - FUZZY_MARGIN)]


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
    fuzzy_why: list[str] = []
    if flt.parent:
        asset = ctx._match_one(normalize(flt.parent), ctx.assets())
        if asset is None and fuzzy_enabled():
            near = nearest(flt.parent, ctx.assets())
            if len(near) == 1:
                asset = near[0][0]
                fuzzy_why.append(f"bulanık eşleşme: {clean(flt.parent, 40)} ≈ {clean(asset.name, 40)}")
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
        exact = [e for e in candidates if normalize(flt.name_contains) in normalize(e.name)]
        if not exact and candidates and fuzzy_enabled():
            exact = [e for e, _ in nearest(flt.name_contains, candidates)[:5]]
            if exact:
                fuzzy_why.append(f"bulanık eşleşme: {clean(flt.name_contains, 40)}")
        candidates = exact
    # shortcut: koşullar varlık başına ayrı istekle denetlenir; 500 varlığı aşarsa entitiesQuery keyFilters'a geç.
    needs_reads = flt.telemetry or flt.attributes or flt.alarm
    if needs_reads and len(candidates) > MAX_DEVICES:
        raise ToolError(f"arama çok geniş ({len(candidates)} varlık); bina ya da profil belirtin")

    buildings = ctx.building_of()
    base_why = ", ".join(filter(None, [clean(flt.profile or "", 40), clean(flt.parent or "", 40), *fuzzy_why]))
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
