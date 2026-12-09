"""G2 testleri: AI arama (sahte LLM + sahte ThingsBoard)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import llm, main, search  # noqa: E402
from tests.fake_tb import ENV_PROFILE, JWT, NOW, FakeTB  # noqa: E402

QUERY = "B Blok'ta son 1 saatte alarmı olan sıcaklık sensörleri"
FILTER = {"parent": "B Blok", "profile": ENV_PROFILE, "alarm": {"since_minutes": 60}}


def _llm(args):
    return lambda messages, tools: llm.LlmReply(tool_calls=[llm.ToolCall(name="search", arguments=args)])


def test_schema_file_matches_model():
    assert json.loads(search.SCHEMA_PATH.read_text(encoding="utf-8")) == search.SearchFilter.model_json_schema()


def test_query_becomes_expected_filter():
    flt = search.build_filter(QUERY, _llm(FILTER))
    assert flt.model_dump(exclude_defaults=True) == FILTER


def test_filter_runs_read_only_and_scoped():
    fake = FakeTB()
    flt = search.SearchFilter(parent="B Blok", profile=ENV_PROFILE, telemetry=[{"key": "temperature", "op": "gt", "value": 0}])
    from app.tools.common import ToolContext

    hits = search.run_filter(ToolContext(fake.tb_client(), now=NOW), flt)
    assert sorted(h["name"] for h in hits) == ["campus-b-101-env", "campus-b-201-env"]
    assert hits[0]["link"].startswith("/entities/devices/") and "temperature" in hits[0]["why"]
    assert fake.mutating_requests() == []

    # görülemeyen (403) cihaz sonuçta çıkmaz
    fake = FakeTB(forbidden={"campus-b-101-env"})
    hits = search.run_filter(ToolContext(fake.tb_client(), now=NOW), flt)
    assert [h["name"] for h in hits] == ["campus-b-201-env"]


def test_unknown_field_returns_422_without_query(monkeypatch):
    fake = FakeTB()
    monkeypatch.setattr(main, "get_tb", fake.client_factory())
    monkeypatch.setattr(llm, "chat", _llm({"sql": "DROP TABLE device"}))
    resp = TestClient(main.app).post("/ai/search", json={"query": QUERY}, headers={"X-Authorization": f"Bearer {JWT}"})
    assert resp.status_code == 422
    assert fake.requests == [("GET", "/api/auth/user")]


def test_search_requires_jwt():
    assert TestClient(main.app).post("/ai/search", json={"query": QUERY}).status_code == 401


# ------------------------------------------------------------------ bulanık eşleşme (TTYT_SEARCH_FUZZY)
def _fake_embed(alias: dict[str, str]):
    slots: list[str] = []  # her farklı metne kendi ekseni: yalnızca alias ile eşlenenler benzer olur

    def embed(texts):
        out = []
        for t in texts:
            t = alias.get(t, t)
            if t not in slots:
                slots.append(t)
            out.append([1.0 if i == slots.index(t) else 0.0 for i in range(64)])
        return out
    return embed


def test_fuzzy_parent_only_with_flag(monkeypatch):
    from app.tools.common import ToolContext

    fake = FakeTB()
    monkeypatch.setattr(search, "_EMBED_CACHE", {})
    monkeypatch.setattr(search, "embed", _fake_embed({"Yrut": "Yurt"}))
    flt = search.SearchFilter(parent="Yrut", profile=ENV_PROFILE)
    monkeypatch.delenv("TTYT_SEARCH_FUZZY", raising=False)
    assert search.run_filter(ToolContext(fake.tb_client(), now=NOW), flt) == []

    monkeypatch.setenv("TTYT_SEARCH_FUZZY", "1")
    hits = search.run_filter(ToolContext(fake.tb_client(), now=NOW), flt)
    assert hits and all(h["name"].startswith("campus-yurt") for h in hits)
    assert "bulanık eşleşme: Yrut ≈ Yurt" in hits[0]["why"]
    assert fake.mutating_requests() == []


def test_fuzzy_without_close_match_or_model_returns_nothing(monkeypatch):
    from app.tools.common import ToolContext

    monkeypatch.setenv("TTYT_SEARCH_FUZZY", "1")
    monkeypatch.setattr(search, "_EMBED_CACHE", {})
    monkeypatch.setattr(search, "embed", _fake_embed({}))  # "Kütüphane" hiçbir binaya benzemez
    flt = search.SearchFilter(parent="Kütüphane")
    assert search.run_filter(ToolContext(FakeTB().tb_client(), now=NOW), flt) == []

    def down(texts):
        raise llm.LlmError("kapalı")

    # gömme modeli kapalıyken yazım hatası karakter benzerliğiyle yine bulunur; tek harfle ayrılan bina belirsizdir
    monkeypatch.setattr(search, "embed", down)
    ctx = ToolContext(FakeTB().tb_client(), now=NOW)
    assert search.run_filter(ctx, search.SearchFilter(parent="Yrut", profile=ENV_PROFILE))
    assert search.run_filter(ctx, search.SearchFilter(parent="C Blok")) == []
