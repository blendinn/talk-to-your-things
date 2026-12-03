"""ThingsBoard istemcisi: yalnızca OKUMA (GET), kullanıcının JWT'siyle.

Güvenlik kuralları (yol haritası, Global Kısıtlar):
- Kullanıcının `X-Authorization` başlığındaki JWT olduğu gibi ThingsBoard'a iletilir.
- JWT hiçbir zaman modele (LLM istemine, araç sonucuna, günlüğe) verilmez.
- Yapay zekâ araçları salt okunurdur; bu sınıfta bilerek yazma (POST/PUT/DELETE) yöntemi yoktur.
"""
from __future__ import annotations

import os
from typing import Any

import httpx

DEFAULT_TB_URL = "http://127.0.0.1:8080"


def tb_base_url() -> str:
    return os.environ.get("TB_URL", DEFAULT_TB_URL).rstrip("/")


class TbError(Exception):
    """ThingsBoard'dan beklenmeyen yanıt ya da erişim hatası."""

    def __init__(self, status: int, message: str):
        super().__init__(f"ThingsBoard {status}: {message}")
        self.status = status
        self.message = message


class TbClient:
    """Tek bir kullanıcı JWT'si adına salt okunur ThingsBoard çağrıları."""

    def __init__(
        self,
        jwt: str | None = None,
        base_url: str | None = None,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 10.0,
    ):
        self._base_url = (base_url or tb_base_url()).rstrip("/")
        # JWT yalnızca başlıkta tutulur; __repr__ ve hata iletilerinde yer almaz.
        self._headers = {"Accept": "application/json"}
        if jwt:
            self._headers["X-Authorization"] = jwt if jwt.lower().startswith("bearer ") else f"Bearer {jwt}"
        self._client = httpx.Client(base_url=self._base_url, timeout=timeout, transport=transport)

    def __repr__(self) -> str:  # JWT sızmasın
        return f"TbClient(base_url={self._base_url!r})"

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "TbClient":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """Salt okunur GET. Başarısızlıkta TbError (JWT iletiye eklenmez)."""
        try:
            resp = self._client.get(path, params=params, headers=self._headers)
        except httpx.HTTPError as exc:
            raise TbError(502, f"erişilemedi: {type(exc).__name__}") from None
        if resp.status_code >= 400:
            raise TbError(resp.status_code, resp.reason_phrase or "hata")
        if not resp.content:
            return None
        return resp.json()

    def current_user(self) -> dict[str, Any]:
        """JWT geçerli mi? `GET /api/auth/user` (401 → TbError(401))."""
        return self.get("/api/auth/user")

    def query_entities(self, query: dict[str, Any]) -> dict[str, Any]:
        """Salt okunur varlık sorgusu (`POST /api/entitiesQuery/find`, G1/G2 için)."""
        return self._readonly_query("/api/entitiesQuery/find", query)

    def query_relations(self, query: dict[str, Any]) -> list[dict[str, Any]]:
        """Salt okunur ilişki sorgusu (`POST /api/relations/info`, G1/G2 için)."""
        return self._readonly_query("/api/relations/info", query)

    def _readonly_query(self, path: str, payload: dict[str, Any]) -> Any:
        allowed = ("/api/entitiesQuery/find", "/api/entitiesQuery/count", "/api/relations", "/api/relations/info")
        if path not in allowed:
            raise ValueError(f"yalnızca salt okunur sorgu uçlarına izin verilir: {path}")
        try:
            resp = self._client.post(path, json=payload, headers=self._headers)
        except httpx.HTTPError as exc:
            raise TbError(502, f"erişilemedi: {type(exc).__name__}") from None
        if resp.status_code >= 400:
            raise TbError(resp.status_code, resp.reason_phrase or "hata")
        return resp.json() if resp.content else None

    def ping(self) -> bool:
        """Kimlik doğrulamasız canlılık yoklaması (sağlık ucu için)."""
        try:
            resp = self._client.get("/api/noauth/userPasswordPolicy")
        except httpx.HTTPError:
            return False
        return resp.status_code == 200
