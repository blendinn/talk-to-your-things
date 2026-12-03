"""ttyt-api ana uygulaması.

Tüm uç noktalar `/ai` önekindedir; nginx `/ai/` yolunu önek soyulmadan buraya iletir.
Servis yalnızca 127.0.0.1:8000 adresini dinler (bkz. ops/ttyt-api.service).
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from . import llm
from .tb_client import TbClient, TbError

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
    toolset: str = Field(default="semantic", pattern="^(semantic|thin)$")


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
def ask(jwt: JwtDep, body: AskRequest) -> dict[str, object]:
    """Doğal dil sorusu. F2'de kimlik doğrulama ve ThingsBoard JWT geçerliliği denetlenir; asıl akış G1'dedir.

    JWT eksikse 401. JWT ThingsBoard tarafından reddedilirse yine 401.
    JWT hiçbir zaman modele verilmez.
    """
    with get_tb(jwt) as tb:
        try:
            tb.current_user()
        except TbError as exc:
            if exc.status in (401, 403):
                raise HTTPException(status_code=401, detail="JWT geçersiz ya da süresi dolmuş") from None
            raise HTTPException(status_code=502, detail="ThingsBoard erişilemedi") from None
    raise HTTPException(status_code=501, detail="ask akışı henüz uygulanmadı (Görev G1)")


app = FastAPI(title="Talk to Your Things ttyt-api", docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(router)
