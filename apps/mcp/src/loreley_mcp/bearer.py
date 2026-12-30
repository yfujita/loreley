"""Bearer トークンの取り出しと、入口の検査(認証・認可設計書 5.2・13.2)。

ここでは有無と形だけを確かめる。有効性と権限は、トークンを渡した先の Search API が判定する。
"""

import re
from collections.abc import Mapping

from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send

# 代理トークン(`chat` が渡す)と、API トークン(外部の MCP クライアント)の形。
TOKEN_PATTERN = re.compile(r"(lrly_)?[A-Za-z0-9_-]{43}")


def bearer_token(headers: Mapping[str, str] | None) -> str | None:
    """`Authorization: Bearer <トークン>` のトークン。ないか、形が違えば `None`。"""
    scheme, _, token = (headers or {}).get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or TOKEN_PATTERN.fullmatch(token) is None:
        return None
    return token


class RequireBearerMiddleware:
    """`open_path` と完全に一致する要求以外は、未定義のパスも含めて Bearer を必須にする。"""

    def __init__(self, app: ASGIApp, *, open_path: str) -> None:
        self._app = app
        self._open_path = open_path

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        is_allowed = (
            scope["type"] != "http"
            or scope["path"] == self._open_path
            or bearer_token(Headers(scope=scope)) is not None
        )
        if is_allowed:
            await self._app(scope, receive, send)
            return
        refusal = PlainTextResponse(
            "Unauthorized", status_code=401, headers={"WWW-Authenticate": "Bearer"}
        )
        await refusal(scope, receive, send)
