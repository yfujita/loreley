"""利用者の認証(認証・認可設計書 5.2・13.3、v0.2 13.1・13.3)。

判定は `api` が行う。ここではセッションの Cookie を `api` の `me` に渡して確かめ、`mcp` に渡す
トークンを返す。資格情報のない要求(guest)には `api` の代理資格情報を使う。権限の判定や、guest が
有効かの判定はしない。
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
GUEST_CREDENTIAL_PATH = "/internal/auth/v1/guest-credential"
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


class _GuestCredential(BaseModel):
    # 検査の失敗はログに出るので、トークンを含みうる入力値を例外に持たせない。
    model_config = ConfigDict(strict=True, hide_input_in_errors=True)

    token: str


class AuthApiClient:
    def __init__(self, http: httpx2.AsyncClient, cookie_name: str) -> None:
        self._http = http
        self._cookie_name = cookie_name

    async def authenticate_asker(
        self, cookies: Mapping[str, str], headers: Mapping[str, str]
    ) -> str:
        """回答の要求を確かめ、`mcp` に渡すトークンを返す。使えなければ `RequestRefusedError`。

        セッションがあればそのトークン、資格情報がなければ guest の代理資格情報。
        """
        if self._is_anonymous(cookies, headers):
            return await self._fetch_guest_token()
        return await self._check_session(cookies)

    async def authenticate_viewer(
        self, cookies: Mapping[str, str], headers: Mapping[str, str]
    ) -> None:
        """状態の要求を確かめる。使えなければ `RequestRefusedError`。"""
        if self._is_anonymous(cookies, headers):
            # Cookie を付けない `me` が通るのは、guest が有効なときだけ。
            await self._require_usable_me(headers={})
            return
        await self._check_session(cookies)

    def _is_anonymous(self, cookies: Mapping[str, str], headers: Mapping[str, str]) -> bool:
        """資格情報が「なし」か。`api` と同じく、Cookie は値が空でも「あり」にする。

        Bearer 以外の方式は、前段のプロキシの認証と両立させるために無視する。
        """
        scheme = headers.get("authorization", "").partition(" ")[0]
        return self._cookie_name not in cookies and scheme.lower() != "bearer"

    async def _check_session(self, cookies: Mapping[str, str]) -> str:
        token = cookies.get(self._cookie_name, "")
        if TOKEN_PATTERN.fullmatch(token) is None:
            raise RequestRefusedError(RequestRefusal.UNAUTHENTICATED)
        # ブラウザの Cookie をそのまま渡さず、セッションの 1 つだけを付ける。
        await self._require_usable_me(headers={"Cookie": f"{self._cookie_name}={token}"})
        return token

    async def _require_usable_me(self, *, headers: Mapping[str, str]) -> None:
        me = await self._call("GET", ME_PATH, _Me, headers=headers)
        if me.password_change_required:
            raise RequestRefusedError(RequestRefusal.PASSWORD_CHANGE_REQUIRED)

    async def _fetch_guest_token(self) -> str:
        # 値は持ち続けない。無効化を次の質問から効かせるために、毎回 `api` に確かめる。
        credential = await self._call("POST", GUEST_CREDENTIAL_PATH, _GuestCredential)
        if TOKEN_PATTERN.fullmatch(credential.token) is None:
            logger.error("auth api returned a malformed guest credential")
            raise RequestRefusedError(RequestRefusal.UNAVAILABLE)
        return credential.token

    async def _call[BodyT: BaseModel](
        self,
        method: str,
        path: str,
        body_type: type[BodyT],
        *,
        headers: Mapping[str, str] | None = None,
    ) -> BodyT:
        """200 の本文を返す。401 は未認証、ほかの失敗は利用できない扱いにする。"""
        try:
            response = await self._http.request(method, path, headers=headers)
        except httpx2.HTTPError:
            logger.exception("auth api request failed: path=%s", path)
            raise RequestRefusedError(RequestRefusal.UNAVAILABLE) from None
        if response.status_code == 401:
            raise RequestRefusedError(RequestRefusal.UNAUTHENTICATED)
        if response.status_code != 200:
            logger.error("auth api request failed: path=%s status=%s", path, response.status_code)
            raise RequestRefusedError(RequestRefusal.UNAVAILABLE)
        try:
            return body_type.model_validate_json(response.content)
        except ValidationError:
            logger.exception("auth api returned an unexpected body: path=%s", path)
            raise RequestRefusedError(RequestRefusal.UNAVAILABLE) from None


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
