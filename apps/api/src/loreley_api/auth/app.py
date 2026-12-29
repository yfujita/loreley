"""Auth API のサブアプリ(`/api/auth/v1`。認証・認可設計書 6 章)。

`install_common_http` は呼ばない(外側の `create_app` がマウント時に設置する)。OpenAPI は作らない
(認証・認可設計書 D15)。
"""

from fastapi import FastAPI

from loreley_api.auth.guard import AccessGate
from loreley_api.auth.router import create_auth_router
from loreley_api.common.concurrency import BlockingRunner
from loreley_api.identity import ApiTokenService, SessionService

# 外側のアプリがサブアプリをマウントする位置。
AUTH_API_PREFIX = "/api/auth/v1"


def create_auth_app(
    *,
    gate: AccessGate,
    sessions: SessionService,
    api_tokens: ApiTokenService,
    runner: BlockingRunner,
) -> FastAPI:
    """マウントするときは、guard に `gate.guard_auth_api` を付ける。"""
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)
    app.include_router(
        create_auth_router(gate=gate, sessions=sessions, api_tokens=api_tokens, runner=runner)
    )
    return app
