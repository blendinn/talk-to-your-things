"""F2 testleri: sağlık ucu, JWT zorunluluğu, salt okunur TB istemcisi, LLM sağlayıcı seçimi."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import llm, main  # noqa: E402
from app.ttyt_client import TbClient, TbError  # noqa: E402

SECRET_JWT = "eyJhbGciOiJIUzUxMiJ9.GIZLI-JWT-DEGERI.imza"


def fake_tb(handler):
    """main.get_tb'yi sahte TTYT taşıyıcısıyla değiştirir."""
    transport = httpx.MockTransport(handler)
    return lambda jwt=None: TbClient(jwt, base_url="http://tb.test", transport=transport)


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    for k in ("LLM_PROVIDER", "OLLAMA_MODEL", "OLLAMA_BASE_URL", "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL", "GEMINI_API_KEY", "GEMINI_MODEL"):
        monkeypatch.delenv(k, raising=False)


def tb_ok(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/api/noauth/userPasswordPolicy":
        return httpx.Response(200, json={"minimumLength": 6})
    if request.url.path == "/api/auth/user":
        if request.headers.get("X-Authorization") == f"Bearer {SECRET_JWT}":
            return httpx.Response(200, json={"email": "tenant@ttyt.local"})
        return httpx.Response(401, json={"message": "Authentication failed"})
    return httpx.Response(404)


# ------------------------------------------------------------------ /ai/health
def test_health_varsayilan_ollama_ve_tb_ok(monkeypatch):
    monkeypatch.setattr(main, "get_tb", fake_tb(tb_ok))
    r = TestClient(main.app).get("/ai/health")
    assert r.status_code == 200
    assert r.json() == {"llm": "ollama", "tb": "ok"}


def test_health_tb_kapaliysa_down(monkeypatch):
    def down(request):
        raise httpx.ConnectError("kapali")

    monkeypatch.setattr(main, "get_tb", fake_tb(down))
    r = TestClient(main.app).get("/ai/health")
    assert r.status_code == 200
    assert r.json() == {"llm": "ollama", "tb": "down"}


def test_health_anthropic_secilince(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setattr(main, "get_tb", fake_tb(tb_ok))
    assert TestClient(main.app).get("/ai/health").json()["llm"] == "anthropic"


# ------------------------------------------------------------------ /ai/ask kimlik
def test_ask_jwt_yoksa_401(monkeypatch):
    monkeypatch.setattr(main, "get_tb", fake_tb(tb_ok))
    r = TestClient(main.app).post("/ai/ask", json={"question": "Dün en sıcak cihaz?"})
    assert r.status_code == 401


def test_ask_jwt_yoksa_bos_govdede_bile_401(monkeypatch):
    monkeypatch.setattr(main, "get_tb", fake_tb(tb_ok))
    r = TestClient(main.app).post("/ai/ask")
    assert r.status_code == 401


def test_ask_gecersiz_jwt_401(monkeypatch):
    monkeypatch.setattr(main, "get_tb", fake_tb(tb_ok))
    r = TestClient(main.app).post(
        "/ai/ask", json={"question": "merhaba"}, headers={"X-Authorization": "Bearer sahte"}
    )
    assert r.status_code == 401


def test_ask_gecerli_jwt_tb_ya_oldugu_gibi_iletilir_ve_yanitta_sizmaz(monkeypatch):
    seen = {}

    def handler(request):
        if request.url.path == "/api/auth/user":
            seen["header"] = request.headers.get("X-Authorization")
        return tb_ok(request)

    monkeypatch.setattr(main, "get_tb", fake_tb(handler))
    # Asıl soru-cevap akışı G1'dedir (tests/test_ask.py); burada gerçek LLM çağrılmaz.
    monkeypatch.setattr(
        main.ask_service, "run_ask", lambda tb, question, toolset, **kw: main.ask_service.AskOutcome(answer="tamam")
    )
    r = TestClient(main.app).post(
        "/ai/ask", json={"question": "merhaba"}, headers={"X-Authorization": f"Bearer {SECRET_JWT}"}
    )
    assert seen["header"] == f"Bearer {SECRET_JWT}"  # olduğu gibi iletildi
    assert r.status_code == 200
    assert r.json()["answer"] == "tamam"
    assert SECRET_JWT not in r.text


def test_ask_gecersiz_govde_422(monkeypatch):
    monkeypatch.setattr(main, "get_tb", fake_tb(tb_ok))
    r = TestClient(main.app).post("/ai/ask", json={"question": ""}, headers={"X-Authorization": f"Bearer {SECRET_JWT}"})
    assert r.status_code == 422


# ------------------------------------------------------------------ TbClient
def test_tb_client_yalniz_okuma():
    assert not any(hasattr(TbClient, m) for m in ("post", "put", "delete", "patch"))


def test_tb_client_jwt_repr_ve_hatada_sizmaz():
    c = TbClient(SECRET_JWT, base_url="http://tb.test", transport=httpx.MockTransport(lambda r: httpx.Response(403)))
    assert SECRET_JWT not in repr(c)
    with pytest.raises(TbError) as e:
        c.get("/api/auth/user")
    assert SECRET_JWT not in str(e.value)


def test_tb_client_query_entities_salt_okunur_ve_jwt_iletir():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["auth"] = request.headers.get("X-Authorization")
        return httpx.Response(200, json={"data": [], "totalElements": 0})

    with TbClient(f"Bearer {SECRET_JWT}", base_url="http://tb.test", transport=httpx.MockTransport(handler)) as c:
        res = c.query_entities({"entityFilter": {"type": "entityType", "entityType": "DEVICE"}})
        assert res["totalElements"] == 0
        assert seen["path"] == "/api/entitiesQuery/find"
        assert seen["auth"] == f"Bearer {SECRET_JWT}"
        with pytest.raises(ValueError):
            c._readonly_query("/api/device", {})


# ------------------------------------------------------------------ llm.py
def test_llm_varsayilan_saglayici_ollama():
    assert llm.provider_name() == "ollama"


def test_llm_bilinmeyen_saglayici(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "foo")
    with pytest.raises(llm.LlmError):
        llm.provider_name()


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_alarms",
            "description": "Alarmları listeler",
            "parameters": {"type": "object", "properties": {"limit": {"type": "integer"}}},
        },
    }
]


def test_llm_ollama_openai_uyumlu_arac_cagrisi():
    captured = {}

    def handler(request):
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": "",
                            "tool_calls": [
                                {"id": "c1", "type": "function", "function": {"name": "list_alarms", "arguments": '{"limit": 5}'}}
                            ],
                        }
                    }
                ]
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    reply = llm.chat([{"role": "user", "content": "alarmlar?"}], TOOLS, client=client)
    assert captured["url"] == "http://127.0.0.1:11434/v1/chat/completions"
    assert captured["body"]["model"] == llm.DEFAULT_OLLAMA_MODEL
    assert captured["body"]["tools"] == TOOLS
    assert reply.provider == "ollama"
    assert reply.tool_calls[0].name == "list_alarms"
    assert reply.tool_calls[0].arguments == {"limit": 5}


def test_llm_ollama_erisilemezse_llmerror():
    def handler(request):
        raise httpx.ConnectError("kapali")

    with pytest.raises(llm.LlmError):
        llm.chat([{"role": "user", "content": "x"}], client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_llm_anthropic_varsayilan_model_ve_arac_cevirisi(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-anahtar")
    captured = {}

    def handler(request):
        captured["body"] = json.loads(request.content)
        captured["key"] = request.headers.get("x-api-key")
        return httpx.Response(
            200, json={"content": [{"type": "tool_use", "id": "t1", "name": "list_alarms", "input": {"limit": 3}}]}
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    reply = llm.chat(
        [{"role": "system", "content": "sistem"}, {"role": "user", "content": "alarmlar?"}], TOOLS, client=client
    )
    assert captured["body"]["model"] == "claude-sonnet-5-5"
    assert captured["body"]["system"] == "sistem"
    assert captured["body"]["tools"][0]["name"] == "list_alarms"
    assert captured["key"] == "test-anahtar"
    assert reply.provider == "anthropic" and reply.tool_calls[0].arguments == {"limit": 3}


def test_llm_anthropic_anahtarsiz_hata(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    with pytest.raises(llm.LlmError):
        llm.chat([{"role": "user", "content": "x"}], client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))))


def test_llm_anthropic_coklu_arac_sonucu_tek_user_mesajinda_birlesir(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-anahtar")
    captured = {}

    def handler(request):
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"content": [{"type": "text", "text": "tamam"}]})

    messages = [
        {"role": "user", "content": "karşılaştır"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {"id": "t1", "type": "function", "function": {"name": "list_alarms", "arguments": '{"limit": 1}'}},
                {"id": "t2", "type": "function", "function": {"name": "list_alarms", "arguments": '{"limit": 2}'}},
            ],
        },
        {"role": "tool", "tool_call_id": "t1", "content": '{"ok": 1}'},
        {"role": "tool", "tool_call_id": "t2", "content": '{"ok": 2}'},
    ]
    reply = llm.chat(messages, TOOLS, client=httpx.Client(transport=httpx.MockTransport(handler)))
    conv = captured["body"]["messages"]
    assert [m["role"] for m in conv] == ["user", "assistant", "user"]
    assert len(conv[2]["content"]) == 2
    assert [b["tool_use_id"] for b in conv[2]["content"]] == ["t1", "t2"]
    assert reply.content == "tamam"


def test_llm_gemini_openai_uyumlu_uc_anahtar_ve_imza(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-anahtar")
    captured = {}

    def handler(request):
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("authorization")
        captured["body"] = json.loads(request.content)
        call = {"id": "c1", "type": "function", "function": {"name": "list_alarms", "arguments": "{\"limit\": 3}"},
                "extra_content": {"google": {"thought_signature": "imza"}}}
        return httpx.Response(200, json={"choices": [{"message": {"content": "", "tool_calls": [call]}}]})

    reply = llm.chat([{"role": "user", "content": "alarmlar?"}], TOOLS, client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert captured["url"] == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    assert captured["auth"] == "Bearer test-anahtar"
    assert captured["body"]["model"] == llm.DEFAULT_GEMINI_MODEL and "reasoning_effort" not in captured["body"]
    assert reply.provider == "gemini" and reply.tool_calls[0].arguments == {"limit": 3}
    assert reply.tool_calls[0].extra_content == {"google": {"thought_signature": "imza"}}


def test_llm_gemini_anahtarsiz_hata(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    with pytest.raises(llm.LlmError):
        llm.chat([{"role": "user", "content": "x"}], client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))))


@pytest.mark.parametrize("broken", ["connect", "404"])
def test_ollama_yoksa_gemini(monkeypatch, broken):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("LLM_FALLBACK", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "k")

    def handler(request):
        if request.url.host == "127.0.0.1":
            if broken == "connect":
                raise httpx.ConnectError("kapalı")
            return httpx.Response(404, text="model not found")
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    msgs = [{"role": "user", "content": "x"}]
    assert llm.chat(msgs, client=client).provider == "gemini"
    with pytest.raises(llm.LlmError):
        llm.chat(msgs, client=client, fallback=False)
    monkeypatch.delenv("GEMINI_API_KEY")
    with pytest.raises(llm.LlmError):
        llm.chat(msgs, client=client)
