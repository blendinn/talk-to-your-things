"""Araçların ortak altyapısı: bağlam (ThingsBoard erişimi), kapsam çözümü, temizleme, kayıt.

KURALLAR (yol haritası "Global Kısıtlar"):
- Araçlar SALT OKUNURDUR. `TbClient` yalnızca GET ve izinli salt okunur sorgu uçlarını çağırır.
- Cihaz adı, öznitelik ve alarm metinleri modele GÜVENİLMEYEN VERİ olarak verilir: `clean()` ile
  denetim karakterleri ayıklanır, uzunluk sınırlanır, sahte sınır işaretçileri bozulur.
- Toplama, sıralama ve zaman hesabı Python'dadır; model SQL ya da tarih hesabı yazmaz.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..tb_client import TbClient, TbError
from ..timeparse import TimeRange, now_local, resolve_range

MAX_DEVICES = 500
MAX_POINTS = 60
UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")

_CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+")
_MARK = re.compile(r"<<|>>|```")


class ToolError(Exception):
    """Modele geri verilen, kullanıcıya anlatılabilir araç hatası (HTTP hatası değildir)."""


def clean(value: object, limit: int = 80) -> str:
    """Güvenilmeyen metni (cihaz adı, alarm metni...) sınırlı ve zararsız tek satıra indirir."""
    text = _CTRL.sub(" ", str(value))
    text = _MARK.sub("", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


_TR = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "â": "a", "î": "i", "û": "u"})
_SUFFIX = re.compile(r"['’`´]\S*")


def normalize(text: str) -> str:
    """Büyük/küçük harf, Türkçe harf, `-_` ve `'` ekini yok sayan eşleştirme anahtarı."""
    t = text.replace("İ", "i").replace("I", "ı").lower().translate(_TR)
    t = _SUFFIX.sub("", t)
    t = re.sub(r"[-_]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


@dataclass(frozen=True)
class Ent:
    id: str
    type: str  # DEVICE | ASSET
    name: str
    profile: str = ""


@dataclass
class Scope:
    label: str
    kind: str  # campus-wide | asset | device
    devices: list[Ent]
    building_of: dict[str, str] = field(default_factory=dict)  # cihaz id -> doğrudan içeren varlık adı

    def building(self, dev: Ent) -> str:
        return self.building_of.get(dev.id, "-")


@dataclass
class ToolResult:
    data: dict[str, Any]
    chart: dict[str, Any] | None = None


class ToolContext:
    """Bir isteğin ömrü boyunca ThingsBoard okuma yardımcıları (hiyerarşi önbellekli)."""

    def __init__(self, tb: TbClient, now: datetime | None = None):
        self.tb = tb
        self.now = now_local(now)
        self._assets: list[Ent] | None = None
        self._devices: list[Ent] | None = None
        self._children: dict[str, list[Ent]] = {}
        self._building_of: dict[str, str] | None = None

    # ------------------------------------------------------------ zaman
    def range(self, period: str | None, start: str | None, end: str | None) -> TimeRange:
        try:
            return resolve_range(period, start, end, self.now)
        except ValueError as exc:
            raise ToolError(str(exc)) from None

    # ------------------------------------------------------------ varlık sorguları
    def _find(self, entity_filter: dict[str, Any], page_size: int = 500, max_pages: int = 4) -> list[Ent]:
        out: list[Ent] = []
        for page in range(max_pages):
            body = {
                "entityFilter": entity_filter,
                "entityFields": [{"type": "ENTITY_FIELD", "key": "name"}, {"type": "ENTITY_FIELD", "key": "type"}],
                "latestValues": [],
                "pageLink": {
                    "pageSize": page_size,
                    "page": page,
                    "sortOrder": {"key": {"type": "ENTITY_FIELD", "key": "name"}, "direction": "ASC"},
                },
            }
            res = self.tb.query_entities(body) or {}
            for row in res.get("data", []):
                eid = row.get("entityId") or {}
                fields = (row.get("latest") or {}).get("ENTITY_FIELD") or {}
                out.append(
                    Ent(
                        id=str(eid.get("id", "")),
                        type=str(eid.get("entityType", "")),
                        name=str((fields.get("name") or {}).get("value", "")),
                        profile=str((fields.get("type") or {}).get("value", "")),
                    )
                )
            if not res.get("hasNext"):
                break
        return out

    def find(self, entity_filter: dict[str, Any]) -> list[Ent]:
        """Genel varlık sorgusu (salt okunur)."""
        return self._find(entity_filter)

    def assets(self) -> list[Ent]:
        if self._assets is None:
            self._assets = self._find({"type": "entityType", "entityType": "ASSET"})
        return self._assets

    def devices(self) -> list[Ent]:
        if self._devices is None:
            self._devices = self._find({"type": "entityType", "entityType": "DEVICE"})
        return self._devices

    def children(self, asset: Ent) -> list[Ent]:
        """Varlığın doğrudan `Contains` çocukları (ASSET ve DEVICE)."""
        if asset.id not in self._children:
            self._children[asset.id] = self._find(
                {
                    "type": "relationsQuery",
                    "rootEntity": {"entityType": "ASSET", "id": asset.id},
                    "direction": "FROM",
                    "maxLevel": 1,
                    "fetchLastLevelOnly": False,
                    "filters": [{"relationType": "Contains", "entityTypes": ["ASSET", "DEVICE"]}],
                }
            )
        return self._children[asset.id]

    def building_of(self) -> dict[str, str]:
        """cihaz id -> onu doğrudan içeren varlığın adı (bina)."""
        if self._building_of is None:
            m: dict[str, str] = {}
            for a in self.assets():
                for ch in self.children(a):
                    if ch.type == "DEVICE":
                        m[ch.id] = a.name
            self._building_of = m
        return self._building_of

    def descendants(self, asset: Ent) -> list[Ent]:
        seen: set[str] = {asset.id}
        stack, devs = [asset], {}
        while stack:
            cur = stack.pop()
            for ch in self.children(cur):
                if ch.id in seen:
                    continue
                seen.add(ch.id)
                if ch.type == "ASSET":
                    stack.append(ch)
                else:
                    devs[ch.id] = ch
        return sorted(devs.values(), key=lambda d: d.name)

    # ------------------------------------------------------------ kapsam
    def resolve_scope(self, scope: str | None, device_type: str | None = None) -> Scope:
        """Serbest metin kapsamı ("A Blok'ta", "kampüs", "campus-a-101-env") cihaz listesine çevirir."""
        bmap = self.building_of()
        want = normalize(scope or "")
        label: str
        kind: str
        devs: list[Ent]
        if want == "tum cihazlar":
            label, kind, devs = "tüm cihazlar", "campus-wide", list(self.devices())
        elif not want or want in ("tum", "tumu", "hepsi", "her yer", "tum kampus", "kampus geneli"):
            kampus = next((a for a in self.assets() if normalize(a.name) == "kampus"), None)
            kampus_devs = self.descendants(kampus) if kampus is not None else []
            if kampus is not None and kampus_devs:
                label, kind, devs = kampus.name, "campus-wide", kampus_devs
            else:
                label, kind, devs = "tüm cihazlar", "campus-wide", list(self.devices())
        else:
            asset = self._match_one(want, self.assets())
            if asset is not None:
                label, kind, devs = asset.name, "asset", self.descendants(asset)
            else:
                dev_all = self.devices()
                exact = [d for d in dev_all if normalize(d.name) == want]
                part = exact or [d for d in dev_all if want in normalize(d.name)]
                if not part:
                    known = ", ".join(clean(a.name, 40) for a in self.assets()[:12]) or "-"
                    raise ToolError(
                        f"kapsam bulunamadı: {clean(scope or '', 60)!r}. Bilinen varlıklar: {known}. "
                        "Kapsamı boş bırakırsanız tüm cihazlar seçilir."
                    )
                label, kind, devs = clean(scope or "", 60), "device", sorted(part, key=lambda d: d.name)
        if device_type:
            wanted = [normalize(t) for t in device_type.split(",") if t.strip()]  # model "env,energy" de gönderiyor
            devs = [d for d in devs if any(t in normalize(d.profile) or t in normalize(d.name) for t in wanted)]
        if not devs:
            raise ToolError(f"kapsamda ({label}) cihaz yok")
        if len(devs) > MAX_DEVICES:
            raise ToolError(f"kapsam çok geniş ({len(devs)} cihaz, sınır {MAX_DEVICES}); daha dar bir kapsam seçin")
        return Scope(label=label, kind=kind, devices=devs, building_of=bmap)

    @staticmethod
    def _match_one(want: str, candidates: list[Ent]) -> Ent | None:
        exact = [c for c in candidates if normalize(c.name) == want]
        if exact:
            return exact[0]
        # kapsam metni varlık adını içeriyor ("dun a blokta" -> "a blok"): en uzun ad kazanır
        inside = [c for c in candidates if normalize(c.name) and normalize(c.name) in want]
        if inside:
            return max(inside, key=lambda c: len(normalize(c.name)))
        return None

    # ------------------------------------------------------------ telemetri
    def ts_values(
        self,
        ent_type: str,
        ent_id: str,
        keys: list[str],
        rng: TimeRange,
        *,
        agg: str = "NONE",
        interval_ms: int = 0,
        limit: int = 100,
        order: str = "ASC",
    ) -> dict[str, list[tuple[int, float]]]:
        params: dict[str, Any] = {
            "keys": ",".join(keys),
            "startTs": rng.start_ms,
            "endTs": rng.end_ms,
            "agg": agg,
            "limit": limit,
            "orderBy": order,
            "useStrictDataTypes": "false",
        }
        if agg != "NONE":
            params["interval"] = max(1, interval_ms or rng.span_ms)
        raw = self.tb.get(f"/api/plugins/telemetry/{ent_type}/{ent_id}/values/timeseries", params) or {}
        out: dict[str, list[tuple[int, float]]] = {}
        for key, rows in raw.items():
            pts: list[tuple[int, float]] = []
            for r in rows or []:
                try:
                    pts.append((int(r["ts"]), float(r["value"])))
                except (KeyError, TypeError, ValueError):
                    continue
            out[key] = sorted(pts)
        return out

    def agg_value(self, dev: Ent, key: str, agg: str, rng: TimeRange) -> tuple[float | None, int]:
        """Tek cihaz için aralık boyunca tek kovada toplama. Döner: (değer, örnek sayısı)."""
        if agg == "AVG":
            avg = self.ts_values(dev.type, dev.id, [key], rng, agg="AVG", limit=1).get(key) or []
            cnt = self.ts_values(dev.type, dev.id, [key], rng, agg="COUNT", limit=1).get(key) or []
            return (avg[0][1] if avg else None), (int(cnt[0][1]) if cnt else 0)
        pts = self.ts_values(dev.type, dev.id, [key], rng, agg=agg, limit=1).get(key) or []
        if not pts:
            return None, 0
        return pts[0][1], 1

    # ------------------------------------------------------------ alarmlar
    def alarms(
        self,
        ent_type: str,
        ent_id: str,
        rng: TimeRange,
        *,
        status: str = "any",
        severities: list[str] | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Varlığın alarmlarını zaman aralığına (`startTs`, yoksa `createdTime`) göre getirir.

        Not: ThingsBoard `/api/v2/alarm` uç noktasının `startTime`/`endTime` parametreleri `startTs`
        (veri zamanı) yerine `createdTime` (veritabanı yazım zamanı) üzerinde süzgeç uygular; geçmişe
        dönük (backfill) yüklenen kampüs verilerinde `createdTime > startTs` olduğu için zaman süzgeci
        Python tarafında `startTs` üzerinden deterministik olarak uygulanır.
        """
        page_size = 100
        matched: list[dict[str, Any]] = []
        for page_idx in range(3):
            params: dict[str, Any] = {
                "pageSize": page_size,
                "page": page_idx,
                "sortProperty": "createdTime",
                "sortOrder": "DESC",
            }
            if status == "active":
                params["statusList"] = ["ACTIVE"]
            elif status == "cleared":
                params["statusList"] = ["CLEARED"]
            if severities:
                params["severityList"] = [s.upper() for s in severities]
            page = self.tb.get(f"/api/v2/alarm/{ent_type}/{ent_id}", params) or {}
            rows = list(page.get("data", []))
            for r in rows:
                ts = int(r.get("startTs") or r.get("createdTime") or 0)
                st = str(r.get("status", ""))
                in_window = rng.start_ms <= ts <= rng.end_ms
                still_active = status == "active" and st.startswith("ACTIVE") and ts <= rng.end_ms
                if in_window or still_active:
                    matched.append(r)
            if not page.get("hasNext") or not rows:
                break
        matched.sort(key=lambda r: int(r.get("startTs") or r.get("createdTime") or 0), reverse=True)
        return matched[: max(1, min(limit, 100))]


# ---------------------------------------------------------------- araç tanımı
class ArgsBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def _drop_empty_unknown(cls, data: Any) -> Any:
        """Model bazen boş uydurma alan ekliyor; boş olanlar atılır, dolu bilinmeyen alan yine reddedilir."""
        if isinstance(data, dict):
            return {k: v for k, v in data.items() if k in cls.model_fields or v not in ("", None)}
        return data


class TimeArgs(ArgsBase):
    period: str | None = Field(
        default=None,
        description="Aralık: yesterday, today, last_1h, last_24h, last_7d, last_30d, this_week, last_week, this_month, last_month.",
    )
    start: str | None = Field(default=None, description="Başlangıç YYYY-MM-DD (İstanbul). Tek gün sorulursa yalnız start ver, end verme.")
    end: str | None = Field(default=None, description="Bitiş YYYY-MM-DD (dahil).")


@dataclass
class Tool:
    name: str
    description: str
    args: type[BaseModel]
    run: Callable[[ToolContext, Any], ToolResult]

    def schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": _strip_titles(self.args.model_json_schema()),
            },
        }


def _strip_titles(node: Any) -> Any:
    if isinstance(node, dict):
        cleaned = {
            k: _strip_titles(v)
            for k, v in node.items()
            if k not in ("title", "additionalProperties")
        }
        any_of = cleaned.get("anyOf")
        if isinstance(any_of, list) and len(any_of) == 2 and {"type": "null"} in any_of:
            non_null = next(item for item in any_of if item != {"type": "null"})
            if isinstance(non_null, dict):
                merged = dict(non_null)
                for k, v in cleaned.items():
                    if k not in ("anyOf", "default"):
                        merged[k] = v
                return merged
        if "default" in cleaned and cleaned["default"] is None:
            cleaned.pop("default", None)
        return cleaned
    if isinstance(node, list):
        return [_strip_titles(v) for v in node]
    return node


def validate_uuid(value: str, what: str = "id") -> str:
    if not UUID_RE.match(value or ""):
        raise ToolError(f"{what} geçerli bir UUID değil")
    return value.lower()


__all__ = [
    "ArgsBase", "Ent", "MAX_POINTS", "Scope", "TbError", "TimeArgs", "Tool", "ToolContext", "ToolError",
    "ToolResult", "clean", "normalize", "validate_uuid",
]
