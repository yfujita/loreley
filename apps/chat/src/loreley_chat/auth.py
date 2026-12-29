"""利用者の認証(認証・認可設計書 5.2・13.3)。

判定は `api` が行う。ここではセッションの Cookie を `api` の `me` に渡して確かめ、`mcp` に渡す
トークンを返す。権限の判定はしない。
"""

import logging
import re
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager

import httpx2
from pydantic import BaseModel, ConfigDict, ValidationError

from loreley_chat.contract import RequestRefusal, RequestRefusedError

logger = logging.getLogger(__name__)

ME_PATH = "/api/auth/v1/me"
CONNECT_TIMEOUT_SECONDS = 3.0
READ_TIMEOUT_SECONDS = 15.0
# `mcp` のヘッダーと `me` の Cookie に載せる前に、形を確かめる。
TOKEN_PATTERN = re.compile(r"(lrly_)?[A-Za-z0-9_-]{43}")


def session_cookie_name(public_origin: str) -> str:
    """`api` が発行するときと同じ規則。`__Host-` は `Secure` が要るので、公開構成だけで使う。"""
    return "__Host-loreley_session" if public_origin else "loreley_session"


class _Me(BaseModel):
    model_config = ConfigDict(strict=True)

    password_change_required: bool


class AuthApiClient:
    def __init__(self, http: httpx2.AsyncClient, cookie_name: str) -> None:
        self._http = http
        self._cookie_name = cookie_name

    async def authenticate(self, cookies: Mapping[str, str]) -> str:
        """セッションが使えるならそのトークン。使えなければ `RequestRefusedError`。"""
        token = cookies.get(self._cookie_name, "")
        if TOKEN_PATTERN.fullmatch(token) is None:
            raise RequestRefusedError(RequestRefusal.UNAUTHENTICATED)
        try:
            # ブラウザの Cookie をそのまま渡さず、セッションの 1 つだけを付ける。
            response = await self._http.get(
                ME_PATH, headers={"Cookie": f"{self._cookie_name}={token}"}
            )
        except httpx2.HTTPError:
            logger.exception("auth api request failed")
            raise RequestRefusedError(RequestRefusal.UNAVAILABLE) from None
        if response.status_code == 401:
            raise RequestRefusedError(RequestRefusal.UNAUTHENTICATED)
        if response.status_code != 200:
            logger.error("auth api request failed: status=%s", response.status_code)
            raise RequestRefusedError(RequestRefusal.UNAVAILABLE)
        try:
            me = _Me.model_validate_json(response.content)
        except ValidationError:
            logger.exception("auth api returned an unexpected body")
            raise RequestRefusedError(RequestRefusal.UNAVAILABLE) from None
        if me.password_change_required:
            raise RequestRefusedError(RequestRefusal.PASSWORD_CHANGE_REQUIRED)
        return token


@asynccontextmanager
async def open_auth_api(
    base_url: str, *, cookie_name: str, transport: httpx2.AsyncBaseTransport | None = None
) -> AsyncIterator[AuthApiClient]:
    """プロセスで 1 つ作り、終了時に接続を閉じる。`transport` はテストの差し替え用。"""
    async with httpx2.AsyncClient(
        base_url=base_url,
        timeout=httpx2.Timeout(READ_TIMEOUT_SECONDS, connect=CONNECT_TIMEOUT_SECONDS),
        follow_redirects=False,
        # 内部ネットワークの通信なので、環境変数のプロキシを経由させない。
        trust_env=False,
        transport=transport,
    ) as http:
        yield AuthApiClient(http, cookie_name)
