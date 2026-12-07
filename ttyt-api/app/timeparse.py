"""Zaman ifadelerini `Europe/Istanbul` saat dilimine göre çözer ("dün", "geçen hafta", tarih aralığı).

Model tarih hesabı yapmaz: araçlara `period` anahtar sözcüğü ya da `start`/`end` tarihi verir, aralığı
burada Python deterministik olarak hesaplar. Türkiye 2016'dan beri kalıcı UTC+3'tedir; saat dilimi
veritabanı (tzdata) yoksa sabit +03:00'a düşülür.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone, tzinfo

try:  # pragma: no cover - ortama bağlı
    from zoneinfo import ZoneInfo

    TZ: tzinfo = ZoneInfo("Europe/Istanbul")
except Exception:  # pragma: no cover
    TZ = timezone(timedelta(hours=3), "Europe/Istanbul")

MAX_SPAN = timedelta(days=366)

# Anahtar sözcük -> kanonik ad (Türkçe karşılıklar dahil).
_ALIASES = {
    "today": "today", "bugun": "today", "bugün": "today",
    "yesterday": "yesterday", "dun": "yesterday", "dün": "yesterday",
    "last_1d": "yesterday",  # model "dün" / tek gün için bunu yazıyor; son 24 saat için last_24h var
    "last_24h": "last_24h", "son_24_saat": "last_24h", "son 24 saat": "last_24h", "son24saat": "last_24h",
    "last_7d": "last_7d", "son_7_gun": "last_7d", "son 7 gün": "last_7d", "son_7_gün": "last_7d", "son hafta": "last_7d",
    "last_30d": "last_30d", "son_30_gun": "last_30d", "son 30 gün": "last_30d", "son_30_gün": "last_30d",
    "this_week": "this_week", "bu_hafta": "this_week", "bu hafta": "this_week",
    "last_week": "last_week", "gecen_hafta": "last_week", "geçen_hafta": "last_week", "geçen hafta": "last_week",
    "gecen hafta": "last_week",
    "this_month": "this_month", "bu_ay": "this_month", "bu ay": "this_month",
    "last_month": "last_month", "gecen_ay": "last_month", "geçen_ay": "last_month", "geçen ay": "last_month",
    "gecen ay": "last_month",
}
PERIODS = ("today", "yesterday", "last_24h", "last_7d", "last_30d", "this_week", "last_week", "this_month", "last_month")


@dataclass(frozen=True)
class TimeRange:
    start_ms: int
    end_ms: int
    label: str

    @property
    def span_ms(self) -> int:
        return self.end_ms - self.start_ms

    def as_dict(self) -> dict[str, object]:
        return {"label": self.label, "start": iso_local(self.start_ms), "end": iso_local(self.end_ms)}


def now_local(now: datetime | None = None) -> datetime:
    if now is None:
        return datetime.now(TZ)
    return now.astimezone(TZ) if now.tzinfo else now.replace(tzinfo=TZ)


def to_ms(dt: datetime) -> int:
    return int(dt.timestamp() * 1000)


def iso_local(ts_ms: int | float) -> str:
    """Epoch ms -> `2026-12-02T14:30:00+03:00` (Europe/Istanbul)."""
    return datetime.fromtimestamp(ts_ms / 1000, TZ).isoformat(timespec="seconds")


def _midnight(d: datetime) -> datetime:
    return datetime.combine(d.date(), time.min, tzinfo=TZ)


def _month_start(d: datetime) -> datetime:
    return datetime(d.year, d.month, 1, tzinfo=TZ)


def _period_range(name: str, now: datetime) -> tuple[datetime, datetime, str]:
    today0 = _midnight(now)
    if name == "today":
        return today0, now, "bugün"
    if name == "yesterday":
        return today0 - timedelta(days=1), today0, "dün"
    if name == "last_24h":
        return now - timedelta(hours=24), now, "son 24 saat"
    if name == "last_7d":
        return now - timedelta(days=7), now, "son 7 gün"
    if name == "last_30d":
        return now - timedelta(days=30), now, "son 30 gün"
    if name == "this_week":  # pazartesi 00:00'dan şimdiye
        return today0 - timedelta(days=now.weekday()), now, "bu hafta"
    if name == "last_week":
        this_mon = today0 - timedelta(days=now.weekday())
        return this_mon - timedelta(days=7), this_mon, "geçen hafta"
    if name == "this_month":
        return _month_start(now), now, "bu ay"
    if name == "last_month":
        first = _month_start(now)
        prev_last = first - timedelta(days=1)
        return _month_start(prev_last), first, "geçen ay"
    raise ValueError(f"bilinmeyen period: {name!r}")


_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_PERIOD_DATES_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:\s*/\s*(\d{4}-\d{2}-\d{2}))?$")
_REL_HOURS_RE = re.compile(r"^(?:last|son)[\s_]+(\d{1,4})[\s_]*(?:h|hr|hour|hours|sa|saat)$")
_REL_DAYS_RE = re.compile(r"^(?:last|son)[\s_]+(\d{1,3})[\s_]*(?:d|day|days|g|gun|gün)$")
_REL_HOURS_COMPACT_RE = re.compile(r"^(?:last|son)(\d{1,4})(?:h|sa|saat)$")
_REL_DAYS_COMPACT_RE = re.compile(r"^(?:last|son)(\d{1,3})(?:d|gun|gün)$")


def _parse_point(text: str, *, end: bool) -> datetime:
    """`YYYY-MM-DD` (gün; bitişte günün sonu = ertesi gün 00:00) ya da ISO tarih-saat. Ofset yoksa İstanbul."""
    text = text.strip()
    try:
        if _DATE_RE.match(text):
            d = datetime.fromisoformat(text).replace(tzinfo=TZ)
            return d + timedelta(days=1) if end else d
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(f"tarih anlaşılamadı: {text!r} (YYYY-MM-DD ya da ISO 8601 bekleniyor)") from None
    return dt.astimezone(TZ) if dt.tzinfo else dt.replace(tzinfo=TZ)


def resolve_range(
    period: str | None = None,
    start: str | None = None,
    end: str | None = None,
    now: datetime | None = None,
) -> TimeRange:
    """Aralığı çözer. Öncelik: `start`/`end` > `period` > varsayılan (son 24 saat).

    - Yalnızca `start` (yalnız tarih) verilirse o günün tamamı; (tarih-saat) verilirse start..şimdi.
    - Gelecekteki bitiş şimdiye kırpılmaz (ThingsBoard kendisi sınırlar); ama başlangıç>=bitiş hatadır.
    """
    n = now_local(now)
    if period and not (start or end):  # model tarihi period alanına da yazıyor: "2026-11-18" ya da "a/b"
        dates = _PERIOD_DATES_RE.match(period.strip())
        if dates:
            start, end = dates.group(1), dates.group(2)
    elif period == "last_1d" and start and end and _DATE_RE.match(start) and _DATE_RE.match(end):
        # model tek günü [gün, ertesi gün] diye yolluyor; last_1d "tek gün" dediği için bitiş atılır
        if _parse_point(end, end=False) - _parse_point(start, end=False) == timedelta(days=1):
            end = None
    if start or end:
        if start:
            s = _parse_point(start, end=False)
            if end:
                e = _parse_point(end, end=True)
            elif _DATE_RE.match(start.strip()):
                e = s + timedelta(days=1)
            else:
                e = n
        else:  # yalnız end
            e = _parse_point(end or "", end=True)
            s = e - timedelta(hours=24)
        label = f"{s.strftime('%Y-%m-%d %H:%M')} – {e.strftime('%Y-%m-%d %H:%M')}"
    else:
        key = (period or "last_24h").strip().lower().replace("-", "_")
        canon = _ALIASES.get(key) or _ALIASES.get(key.replace("_", " "))
        if canon is not None:
            s, e, label = _period_range(canon, n)
        else:
            mh = _REL_HOURS_RE.match(key) or _REL_HOURS_COMPACT_RE.match(key)
            md = _REL_DAYS_RE.match(key) or _REL_DAYS_COMPACT_RE.match(key)
            if mh:
                hours = int(mh.group(1))
                if hours < 1:
                    raise ValueError("saat aralığı en az 1 olmalı")
                s, e, label = n - timedelta(hours=hours), n, f"son {hours} saat"
            elif md:
                days = int(md.group(1))
                if days < 1:
                    raise ValueError("gün aralığı en az 1 olmalı")
                s, e, label = n - timedelta(days=days), n, f"son {days} gün"
            else:
                raise ValueError(f"bilinmeyen period: {period!r}. Geçerli: {', '.join(PERIODS)} ya da start/end tarihi")
    if e <= s:
        raise ValueError("bitiş, başlangıçtan sonra olmalı")
    if e - s > MAX_SPAN:
        raise ValueError("zaman aralığı en fazla 366 gün olabilir")
    return TimeRange(to_ms(s), to_ms(e), label)
