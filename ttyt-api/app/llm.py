"""LLM katmanı: `chat(messages, tools) -> LlmReply`.

Sağlayıcı `LLM_PROVIDER` ile seçilir:
- `ollama` (VARSAYILAN): yerel model, OpenAI uyumlu `/v1/chat/completions` uç noktası.
  Adres `OLLAMA_BASE_URL` (varsayılan `http://127.0.0.1:11434/v1`), model `OLLAMA_MODEL`.
- `anthropic`: bulut modeli (RQ2 karşılaştırması için). Varsayılan model `claude-sonnet-5-5`
  (`ANTHROPIC_MODEL`). Anahtar yalnızca `ANTHROPIC_API_KEY` ortam değişkeninden okunur.

`messages` ve `tools` OpenAI biçimindedir; sağlayıcıya göre burada çevrilir.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any

import httpx

DEFAULT_PROVIDER = "ollama"
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434/v1"
DEFAULT_OLLAMA_MODEL = "gemma4:12b"
# Düşünme kapalı: araç çağrılı soru-cevapta düşünme doğruluğu artırmıyor, yalnız yavaşlatıyor (boş değer = istek alanını gönderme)
DEFAULT_REASONING_EFFORT = "none"
DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5-5"
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"


@dataclass
class ToolCall:
    name: str
    arguments: dict[str, Any]
    id: str = ""


@dataclass
class LlmReply:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    model: str = ""
    provider: str = ""


class LlmError(Exception):
    """Model çağrısı başarısız (erişilemez, hatalı yanıt, yapılandırma)."""


def provider_name() -> str:
    name = os.environ.get("LLM_PROVIDER", DEFAULT_PROVIDER).strip().lower() or DEFAULT_PROVIDER
    if name not in ("ollama", "anthropic"):
        raise LlmError(f"bilinmeyen LLM_PROVIDER: {name!r} (ollama|anthropic)")
    return name


def model_name(provider: str | None = None) -> str:
    provider = provider or provider_name()
    if provider == "ollama":
        return os.environ.get("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    return os.environ.get("ANTHROPIC_MODEL", DEFAULT_ANTHROPIC_MODEL)


def _parse_args(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        raise LlmError("araç argümanları JSON değil") from None
    if not isinstance(value, dict):
        raise LlmError("araç argümanları nesne değil")
    return value


# ---------------------------------------------------------------- Ollama (OpenAI uyumlu)
def _chat_ollama(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
    client: httpx.Client,
    temperature: float,
) -> LlmReply:
    base = os.environ.get("OLLAMA_BASE_URL", DEFAULT_OLLAMA_URL).rstrip("/")
    model = model_name("ollama")
    body: dict[str, Any] = {"model": model, "messages": messages, "stream": False, "temperature": temperature}
    if tools:
        body["tools"] = tools
    effort = os.environ.get("OLLAMA_REASONING_EFFORT", DEFAULT_REASONING_EFFORT).strip()
    if effort:
        body["reasoning_effort"] = effort
    try:
        resp = client.post(f"{base}/chat/completions", json=body)
    except httpx.HTTPError as exc:
        raise LlmError(f"Ollama erişilemedi: {type(exc).__name__}") from None
    if resp.status_code != 200:
        raise LlmError(f"Ollama {resp.status_code}: {resp.text[:200]}")
    try:
        msg = resp.json()["choices"][0]["message"]
    except (KeyError, IndexError, ValueError):
        raise LlmError("Ollama yanıtı beklenen biçimde değil") from None
    calls = [
        ToolCall(
            name=c["function"]["name"],
            arguments=_parse_args(c["function"].get("arguments")),
            id=c.get("id", ""),
        )
        for c in (msg.get("tool_calls") or [])
    ]
    return LlmReply(content=msg.get("content") or "", tool_calls=calls, model=model, provider="ollama")


# ---------------------------------------------------------------- Anthropic
def _to_anthropic(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    system_parts: list[str] = []
    out: list[dict[str, Any]] = []
    for m in messages:
        role = m.get("role")
        if role == "system":
            system_parts.append(str(m.get("content", "")))
        elif role == "tool":
            block = {
                "type": "tool_result",
                "tool_use_id": m.get("tool_call_id", ""),
                "content": str(m.get("content", "")),
            }
            if out and out[-1].get("role") == "user" and isinstance(out[-1].get("content"), list):
                out[-1]["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
        elif role == "assistant" and m.get("tool_calls"):
            blocks: list[dict[str, Any]] = []
            if m.get("content"):
                blocks.append({"type": "text", "text": m["content"]})
            for c in m["tool_calls"]:
                blocks.append(
                    {
                        "type": "tool_use",
                        "id": c.get("id", ""),
                        "name": c["function"]["name"],
                        "input": _parse_args(c["function"].get("arguments")),
                    }
                )
            out.append({"role": "assistant", "content": blocks})
        else:
            out.append({"role": role, "content": m.get("content", "")})
    return "\n\n".join(system_parts), out


def _chat_anthropic(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
    client: httpx.Client,
    temperature: float,
) -> LlmReply:
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not key:
        raise LlmError("ANTHROPIC_API_KEY tanımlı değil")
    model = model_name("anthropic")
    system, conv = _to_anthropic(messages)
    body: dict[str, Any] = {"model": model, "max_tokens": 1024, "messages": conv, "temperature": temperature}
    if system:
        body["system"] = system
    if tools:
        body["tools"] = [
            {
                "name": t["function"]["name"],
                "description": t["function"].get("description", ""),
                "input_schema": t["function"].get("parameters", {"type": "object", "properties": {}}),
            }
            for t in tools
        ]
    headers = {"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION, "content-type": "application/json"}
    try:
        resp = client.post(ANTHROPIC_URL, json=body, headers=headers)
    except httpx.HTTPError as exc:
        raise LlmError(f"Anthropic erişilemedi: {type(exc).__name__}") from None
    if resp.status_code != 200:
        raise LlmError(f"Anthropic {resp.status_code}")
    try:
        blocks = resp.json()["content"]
    except (KeyError, ValueError):
        raise LlmError("Anthropic yanıtı beklenen biçimde değil") from None
    text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
    calls = [
        ToolCall(name=b["name"], arguments=b.get("input") or {}, id=b.get("id", ""))
        for b in blocks
        if b.get("type") == "tool_use"
    ]
    return LlmReply(content=text, tool_calls=calls, model=model, provider="anthropic")


# ---------------------------------------------------------------- giriş noktası
def chat(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None = None,
    *,
    client: httpx.Client | None = None,
    temperature: float = 0.0,
) -> LlmReply:
    """Seçili sağlayıcıya sohbet isteği gönderir.

    `tools` OpenAI biçimindedir: `[{"type": "function", "function": {name, description, parameters}}]`.
    """
    provider = provider_name()
    timeout = float(os.environ.get("LLM_TIMEOUT", "120"))
    owns = client is None
    client = client or httpx.Client(timeout=timeout)
    try:
        if provider == "ollama":
            return _chat_ollama(messages, tools, client, temperature)
        return _chat_anthropic(messages, tools, client, temperature)
    finally:
        if owns:
            client.close()
