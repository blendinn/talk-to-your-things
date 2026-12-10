"""ttyt-api ana uygulaması.

Tüm uç noktalar `/ai` önekindedir; nginx `/ai/` yolunu önek soyulmadan buraya iletir.
Servis yalnızca 127.0.0.1:8000 adresini dinler (bkz. ops/ttyt-api.service).
"""
from __future__ import annotations

import threading
import time
from contextlib import asynccontextmanager
from functools import partial
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from . import ask as ask_service
from . import explain as explain_service
from . import llm
from . import search as search_service
from .ttyt_client import TbClient, TbError
from .timeparse import now_local
from .tools.common import ToolError

router = APIRouter(prefix="/ai", tags=["ai"])


def get_tb(jwt: str | None = None) -> TbClient:
    """Test için ezilebilir TbClient üreticisi (ana uygulama modülü düzeyinde)."""
    return TbClient(jwt)


def require_jwt(x_authorization: Annotated[str | None, Header()] = None) -> str:
    """Kullanıcının `X-Authorization` başlığındaki JWT'yi zorunlu kılar.

    Bağımlılık olarak çalıştığı için gövde doğrulamasından önce 401 döner.
    JWT hiçbir zaman modele veya hata yanıtına eklenmez.
    """
    if not x_authorization or not x_authorization.strip():
        raise HTTPException(status_code=401, detail="X-Authorization başlığı (JWT) gerekli")
    return x_authorization.strip()


JwtDep = Annotated[str, Depends(require_jwt)]


class HealthResponse(BaseModel):
    llm: str
    tb: str


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    toolset: Literal["semantic", "thin"] = "semantic"


class ToolCallItem(BaseModel):
    name: str
    arguments: dict[str, Any]
    ok: bool = True
    error: str | None = None


class AskResponse(BaseModel):
    answer: str
    tool_calls: list[ToolCallItem]
    chart: dict[str, Any] | None = None


@router.get("/health")
def health() -> HealthResponse:
    """`{"llm": "<sağlayıcı>", "tb": "ok"|"down"}`. Kimlik doğrulaması gerekmez."""
    try:
        provider = llm.provider_name()
    except llm.LlmError:
        provider = "invalid"
    with get_tb() as tb:
        tb_state = "ok" if tb.ping() else "down"
    return HealthResponse(llm=provider, tb=tb_state)


@router.post("/ask")
def ask(jwt: JwtDep, body: AskRequest) -> AskResponse:
    """Doğal dil sorusu (`POST /ai/ask {question, toolset}`).

    JWT eksikse veya TTYT tarafından reddedilirse 401 döner.
    JWT hiçbir zaman modele veya hata yanıtına verilmez.
    """
    with get_tb(jwt) as tb:
        try:
            tb.current_user()
            outcome = ask_service.run_ask(
                tb,
                body.question,
                body.toolset,
                redact_secret=jwt,
            )
        except TbError as exc:
            if exc.status in (401, 403):
                raise HTTPException(status_code=401, detail="JWT geçersiz ya da süresi dolmuş") from None
            raise HTTPException(status_code=502, detail="Talk to Your Things veri servisine erişilemedi") from None
        except llm.LlmError as exc:
            detail = ask_service._scrub_secret(f"Dil modeli yanıt veremedi: {exc}", jwt)
            raise HTTPException(status_code=502, detail=detail) from None
    return AskResponse(
        answer=outcome.answer,
        tool_calls=[
            ToolCallItem(name=c.name, arguments=c.arguments, ok=c.ok, error=c.error)
            for c in outcome.tool_calls
        ],
        chart=outcome.chart,
    )


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)


class SearchHit(BaseModel):
    entity_type: str
    id: str
    name: str
    why: str
    link: str


@router.post("/search")
def search(jwt: JwtDep, body: SearchRequest) -> list[SearchHit]:
    """AI arama: cümleyi doğrulanmış süzgece çevirir ve kullanıcının yetkisiyle çalıştırır."""
    with get_tb(jwt) as tb:
        try:
            tb.current_user()
            return [SearchHit(**hit) for hit in search_service.search(tb, body.query)]
        except TbError as exc:
            if exc.status in (401, 403):
                raise HTTPException(status_code=401, detail="JWT geçersiz ya da süresi dolmuş") from None
            raise HTTPException(status_code=502, detail="Talk to Your Things veri servisine erişilemedi") from None
        except (search_service.FilterError, ToolError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        except llm.LlmError as exc:
            detail = ask_service._scrub_secret(f"Dil modeli yanıt veremedi: {exc}", jwt)
            raise HTTPException(status_code=502, detail=detail) from None


internal = APIRouter(prefix="/internal", tags=["internal"])  # nginx bu yolu iletmez; yalnızca 127.0.0.1


@internal.post("/explain")
def explain_alarm(data: dict[str, Any]) -> dict[str, Any]:
    """G3: kural zincirinden gelen uyarıya ya da alarma kısa açıklama ekler."""
    try:
        if explain_service.is_alarm(data):
            return explain_service.explain_alarm(data)
        return {**data, "aciklama": explain_service.explain(data)}
    except llm.LlmError:
        raise HTTPException(status_code=502, detail="Dil modeli yanıt veremedi") from None


def warm_up(attempts: int = 6, wait: float = 10.0) -> None:
    """Yerel modeli yükler ve Sor/Ara sabit komutlarını önbelleğe okutur; ilk kullanıcı beklemesin."""
    for _ in range(attempts):
        try:
            if llm.provider_name() != "ollama":
                return  # bulut modeli: ısıtma gereksiz ve ücretli
            local = partial(llm.chat, fallback=False)  # ısıtma yalnız yerel modele; buluta ücretli istek gitmesin
            local(
                [{"role": "system", "content": ask_service.build_system_prompt("semantic", now_local())}, {"role": "user", "content": "Merhaba"}],
                [t.schema() for t in ask_service.get_tools("semantic")],
            )
            search_service.build_filter("cihazlar", local)
            return
        except search_service.FilterError:
            return  # süzgeç geçersiz olsa da komut okunmuştur
        except llm.LlmError:
            time.sleep(wait)  # açılışta Ollama henüz hazır olmayabilir


def keep_warm() -> None:
    day = None
    while True:  # gün dönünce istem değişir; ilk kullanıcı beklemesin diye yeniden okutulur
        if now_local().date() != day:
            day = now_local().date()
            warm_up()
        time.sleep(60)


@asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=keep_warm, daemon=True).start()
    yield


app = FastAPI(title="Talk to Your Things ttyt-api", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
app.include_router(router)
app.include_router(internal)
