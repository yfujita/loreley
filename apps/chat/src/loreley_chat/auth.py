"""利用者の認証(認証・認可設計書 v0.3 13.3)。

`chat` が受け取る資格情報は、`web`(nginx)がセッションか guest に代えて付ける代理トークンだけで、
セッションの Cookie は見ない。使えるかは `api` が判定し、ここでは形を確かめて `api` に問い合わせる。
LLM を使う前に確かめるので、直接呼ばれても、使える代理トークンがなければ料金は発生しない。
"""

import logging
import re
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from http import HTTPStatus

import httpx2

from loreley_chat.contract import RequestRefusal, RequestRefusedError

logger = logging.getLogger(__name__)

DELEGATED_CREDENTIAL_PATH = "/internal/auth/v1/delegated-credential"
CONNECT_TIMEOUT_SECONDS = 3.0
READ_TIMEOUT_SECONDS = 15.0
# `api` と `mcp` のヘッダーに載せる前に、形を確かめる。
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")

# ここにないステータス(204 以外)は、利用できない扱いにする。
_REFUSAL_BY_STATUS = {
    HTTPStatus.UNAUTHORIZED: RequestRefusal.UNAUTHENTICATED,
    HTTPStatus.FORBIDDEN: RequestRefusal.PASSWORD_CHANGE_REQUIRED,
}


class AuthApiClient:
    def __init__(self, http: httpx2.AsyncClient) -> None:
        self._http = http

    async def authenticate(self, headers: Mapping[str, str]) -> str:
        """要求の代理トークンを確かめて返す。使えなければ `RequestRefusedError`。"""
        scheme, _, token = headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or TOKEN_PATTERN.fullmatch(token) is None:
            raise RequestRefusedError(RequestRefusal.UNAUTHENTICATED)
        # 結果は持ち続けない。失効と権限の変更を次の質問から効かせるために、毎回確かめる。
        await self._require_usable(token)
        return token

    async def _require_usable(self, token: str) -> None:
        try:
            response = await self._http.get(
                DELEGATED_CREDENTIAL_PATH, headers={"Authorization": f"Bearer {token}"}
            )
        except httpx2.HTTPError:
            logger.exception("auth api request failed: path=%s", DELEGATED_CREDENTIAL_PATH)
            raise RequestRefusedError(RequestRefusal.UNAVAILABLE) from None
        if response.status_code == HTTPStatus.NO_CONTENT:
            return
        refusal = _REFUSAL_BY_STATUS.get(response.status_code)
        if refusal is None:
            logger.error(
                "auth api request failed: path=%s status=%s",
                DELEGATED_CREDENTIAL_PATH,
                response.status_code,
            )
            refusal = RequestRefusal.UNAVAILABLE
        raise RequestRefusedError(refusal)


@asynccontextmanager
async def open_auth_api(
    base_url: str, *, transport: httpx2.AsyncBaseTransport | None = None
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
        yield AuthApiClient(http)
