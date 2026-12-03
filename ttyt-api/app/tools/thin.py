"""İnce araç seti: ThingsBoard REST uçlarını neredeyse olduğu gibi sarar (RQ2'nin ablasyon tabanı).

Dört araç: `list_entities`, `list_relations`, `list_alarms`, `get_timeseries`. Toplama, bina-cihaz
hiyerarşisini gezme ve karşılaştırma modele bırakılır; bu yüzden anlamsal araç setinden daha fazla
araç çağrısı ister. Tüm araçlar SALT OKUNURDUR; kimlikler UUID olarak doğrulanır.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from .common import (
    ArgsBase,
    TbError,
    TimeArgs,
    Tool,
    ToolContext,
    ToolError,
    ToolResult,
    clean,
    validate_uuid,
)
from .series import series_result
from ..timeparse import iso_local

EntityKind = Literal["DEVICE", "ASSET"]


# ------------------------------------------------------------------ list_entities
class ListEntitiesArgs(ArgsBase):
    entity_type: EntityKind = Field(description="DEVICE ya da ASSET (bina, kampüs).")
    name_contains: str | None = Field(default=None, max_length=80, description="Ad içinde geçen metin (büyük/küçük harf duyarsız).")
    profile: str | None = Field(default=None, max_length=80, description="Profil adı süzgeci, ör. 'campus-env-sensor', 'Building'.")
    limit: int = Field(default=50, ge=1, le=100)


def _list_entities(ctx: ToolContext, a: ListEntitiesArgs) -> ToolResult:
    ents = ctx.find({"type": "entityType", "entityType": a.entity_type})
    if a.name_contains:
        needle = a.name_contains.lower()
        ents = [e for e in ents if needle in e.name.lower()]
    if a.profile:
        ents = [e for e in ents if e.profile.lower() == a.profile.lower()]
    ents = sorted(ents, key=lambda e: e.name)
    shown = ents[: a.limit]
    return ToolResult(
        {
            "entity_type": a.entity_type,
            "count": len(ents),
            "truncated": len(ents) > len(shown),
            "entities": [{"id": e.id, "name": clean(e.name), "profile": clean(e.profile, 40)} for e in shown],
        }
    )


# ------------------------------------------------------------------ list_relations
class ListRelationsArgs(ArgsBase):
    entity_type: EntityKind
    entity_id: str = Field(description="Varlığın UUID'si (list_entities çıktısından).")
    direction: Literal["FROM", "TO"] = Field(default="FROM", description="FROM: varlığın içerdikleri (çocuklar); TO: varlığı içerenler (üst).")
    relation_type: str = Field(default="Contains", max_length=40)


def _list_relations(ctx: ToolContext, a: ListRelationsArgs) -> ToolResult:
    eid = validate_uuid(a.entity_id, "entity_id")
    side = "from" if a.direction == "FROM" else "to"
    other = "to" if a.direction == "FROM" else "from"
    try:
        rows = ctx.tb.get(
            "/api/relations/info",
            {f"{side}Id": eid, f"{side}Type": a.entity_type},
        ) or []
    except TbError as exc:
        if exc.status in (403, 404):
            raise ToolError("bu varlığa erişim yok ya da bulunamadı") from None
        raise
    if a.relation_type:
        rows = [r for r in rows if not r.get("type") or r.get("type") == a.relation_type]
    out: list[dict[str, Any]] = []
    for r in rows[:100]:
        ref = r.get(other) or {}
        out.append(
            {
                "entity_type": str(ref.get("entityType", "")),
                "id": str(ref.get("id", "")),
                "name": clean(r.get(f"{other}Name", "")),
                "relation": clean(r.get("type", ""), 30),
            }
        )
    return ToolResult({"direction": a.direction, "count": len(rows), "truncated": len(rows) > len(out), "related": out})


# ------------------------------------------------------------------ list_alarms
class ListAlarmsArgs(TimeArgs):
    entity_type: EntityKind
    entity_id: str = Field(description="Varlığın UUID'si.")
    status: Literal["any", "active", "cleared"] = "any"
    severity: Literal["CRITICAL", "MAJOR", "MINOR", "WARNING", "INDETERMINATE"] | None = None
    limit: int = Field(default=20, ge=1, le=50)


def _list_alarms(ctx: ToolContext, a: ListAlarmsArgs) -> ToolResult:
    eid = validate_uuid(a.entity_id, "entity_id")
    rng = ctx.range(a.period or ("last_24h" if not (a.start or a.end) else None), a.start, a.end)
    try:
        rows = ctx.alarms(a.entity_type, eid, rng, status=a.status, severities=[a.severity] if a.severity else None, limit=a.limit)
    except TbError as exc:
        if exc.status in (403, 404):
            raise ToolError("bu varlığa erişim yok ya da bulunamadı") from None
        raise
    return ToolResult(
        {
            "range": rng.as_dict(),
            "count": len(rows),
            "alarms": [
                {
                    "type": clean(r.get("type", "")),
                    "severity": clean(r.get("severity", ""), 20),
                    "status": clean(r.get("status", ""), 24),
                    "originator": clean(r.get("originatorName", "")),
                    "started": iso_local(int(r.get("startTs") or r.get("createdTime") or 0)),
                }
                for r in rows[: a.limit]
            ],
        }
    )


# ------------------------------------------------------------------ get_timeseries
class ThinTimeseriesArgs(TimeArgs):
    entity_type: EntityKind = "DEVICE"
    entity_id: str = Field(description="Varlığın UUID'si.")
    key: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,64}$", description="Telemetri anahtarı, ör. 'temperature'.")
    agg: Literal["MIN", "MAX", "AVG", "SUM", "COUNT"] | None = Field(
        default=None,
        description="Toplama işlevi. Aralıkta 60'tan fazla ham nokta varsa agg (AVG, MAX, MIN, SUM, COUNT) ZORUNLUDUR.",
    )
    interval_minutes: int | None = Field(default=None, ge=1, le=10_080)


def _thin_timeseries(ctx: ToolContext, a: ThinTimeseriesArgs) -> ToolResult:
    eid = validate_uuid(a.entity_id, "entity_id")
    rng = ctx.range(a.period or ("last_24h" if not (a.start or a.end) else None), a.start, a.end)
    from .common import Ent

    ent = Ent(id=eid, type=a.entity_type, name=f"{a.entity_type.lower()}:{eid[:8]}")
    try:
        return series_result(ctx, ent, a.key, rng, a.agg, a.interval_minutes)
    except TbError as exc:
        if exc.status in (403, 404):
            raise ToolError("bu varlığın telemetrisine erişim yok ya da bulunamadı") from None
        raise


THIN_TOOLS: list[Tool] = [
    Tool("list_entities", "Cihaz (DEVICE) ya da varlık/bina (ASSET) listeler; ad ve profil süzgeci verilebilir. Kimlikleri (UUID) döndürür.", ListEntitiesArgs, _list_entities),
    Tool("list_relations", "Bir varlığın ilişkilerini listeler (ör. bir binanın içerdiği cihazlar: direction=FROM, relation_type=Contains).", ListRelationsArgs, _list_relations),
    Tool("list_alarms", "Bir varlığın alarmlarını zaman aralığında listeler (en fazla 50).", ListAlarmsArgs, _list_alarms),
    Tool("get_timeseries", "Bir varlığın telemetri anahtarının zaman serisini getirir. En fazla 60 nokta döner; 60'tan fazla ham örnek varsa agg zorunludur.", ThinTimeseriesArgs, _thin_timeseries),
]

__all__ = ["THIN_TOOLS"]
