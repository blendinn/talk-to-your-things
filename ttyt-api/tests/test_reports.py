"""E1 testleri: sabit kampüs verisinde (faz3/data_s2) bina özetleri ve tek Telegram gönderimi."""
from __future__ import annotations

import csv
import json
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import reports  # noqa: E402
from app.reports import DeviceStats, summarize  # noqa: E402
from app.tb_client import TbClient  # noqa: E402

DATA = Path(__file__).resolve().parents[2] / "faz3" / "data_s2"
T0, T1 = datetime(2026, 11, 1, tzinfo=timezone.utc), datetime(2026, 11, 8, tzinfo=timezone.utc)


def _load():
    building = {d["name"]: d["building"] for d in json.loads((DATA / "devices.json").read_text(encoding="utf-8"))}
    vals = defaultdict(list)
    with open(DATA / "samples.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["key"] == "temperature":
                vals[row["device"]].append(float(row["value"]))
    return building, vals


def test_building_stats_match_raw_samples():
    building, vals = _load()
    alarms = {"campus-a-101-env": ["K1 anomaly", "High temperature", "K1 anomaly"]}
    devs = {
        n: DeviceStats(building[n], len(v), statistics.fmean(v), min(v), max(v), alarms.get(n, []))
        for n, v in vals.items()
    }
    rep = summarize(devs, T0, T1)
    per_b = defaultdict(list)
    for n, v in vals.items():
        per_b[building[n]] += v
    assert set(rep.buildings) == set(per_b)
    for b, v in per_b.items():
        assert abs(rep.buildings[b]["avg"] - statistics.fmean(v)) < 1e-9
        assert rep.buildings[b]["min"] == min(v) and rep.buildings[b]["max"] == max(v)
    assert rep.alarm_total == 3 and rep.anomaly_events == 2
    assert rep.top_devices == [("campus-a-101-env", 3)]
    assert rep.buildings[building["campus-a-101-env"]]["alarms"] == 3
    assert "Toplam alarm: 3" in rep.text and "<table>" in rep.html


def test_collect_skips_devices_outside_buildings():
    def handler(req: httpx.Request) -> httpx.Response:
        p = req.url.path
        assert req.method == "GET"
        if p == "/api/tenant/devices":
            return httpx.Response(200, json={"data": [{"id": {"id": "d1"}, "name": "kampus-1"}, {"id": {"id": "d2"}, "name": "yuk-1"}]})
        if p == "/api/relations/info":
            rel = [{"type": "Contains", "fromName": "A Blok"}] if req.url.params["toId"] == "d1" else []
            return httpx.Response(200, json=rel)
        if p.endswith("/values/timeseries"):
            v = {"COUNT": 4, "AVG": 21.5, "MIN": 20.0, "MAX": 23.0}[req.url.params["agg"]]
            return httpx.Response(200, json={"temperature": [{"ts": 1, "value": str(v)}]})
        if p.startswith("/api/alarm/DEVICE/"):
            return httpx.Response(200, json={"data": [{"type": "K1 anomaly"}]})
        return httpx.Response(404)

    tb = TbClient("jwt", base_url="http://tb.test", transport=httpx.MockTransport(handler))
    rep = reports.build_weekly_report(tb, T0, T1)
    assert list(rep.buildings) == ["A Blok"]
    assert rep.buildings["A Blok"] == {"avg": 21.5, "min": 20.0, "max": 23.0, "alarms": 1}


def test_send_telegram_posts_once(monkeypatch):
    sent = []

    def handler(req: httpx.Request) -> httpx.Response:
        sent.append(req)
        return httpx.Response(200, json={"ok": True})

    monkeypatch.setenv("TTYT_TELEGRAM_BOT_TOKEN", "SAHTE-TOKEN")
    monkeypatch.setenv("TTYT_TELEGRAM_CHAT_ID", "42")
    monkeypatch.setenv("TTYT_TELEGRAM_API", "http://tg.test")
    reports.send_telegram("rapor", transport=httpx.MockTransport(handler))
    assert len(sent) == 1
    assert sent[0].url.path == "/botSAHTE-TOKEN/sendMessage"
    assert json.loads(sent[0].content) == {"chat_id": "42", "text": "rapor"}


def test_summary_with_unknown_number_is_dropped():
    from app import llm

    rep = summarize({"d": DeviceStats("A Blok", 4, 21.5, 20.0, 23.0)}, T0, T1)
    plain = rep.text
    reports.add_summary(rep, lambda m, t: llm.LlmReply(content="A Blok ortalaması 99,9 derece."))
    assert rep.text == plain

    def down(m, t):
        raise llm.LlmError("kapalı")

    assert reports.add_summary(rep, down).text == plain
    reports.add_summary(rep, lambda m, t: llm.LlmReply(content="A Blok ortalaması 21,5 derece."))
    assert rep.text.startswith("A Blok ortalaması 21,5 derece.\n\n") and rep.text.endswith(plain)
