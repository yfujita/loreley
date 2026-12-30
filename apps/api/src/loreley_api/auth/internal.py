"""compose の内部ネットワーク向けのサブアプリ(`/internal/auth/v1`。認証・認可設計書 v0.3 6.5)。

EP は、`web`(nginx)の `auth_request` が代理トークンを受け取る AU-10 と、`chat` が代理トークンを
確かめる AU-11 だけ。guard は付けない: どちらも、送られた資格情報(なければ guest)で Search API を
呼べば得られる範囲を超えない。**ここに EP を足すと、内部ネットワークから誰でも呼べる**。
`/api/` の外に置くので、`web` はブラウザの要求を中継しない。OpenAPI は作らない。
"""

from http import HTTPStatus

from fastapi import FastAPI, Request, Response

from loreley_api.auth.guard import AccessGate
from loreley_api.auth.request_input import reject_unknown_query

# 外側のアプリがサブアプリをマウントする位置。
INTERNAL_AUTH_API_PREFIX = "/internal/auth/v1"
# nginx が `auth_request_set` で受け取り、`chat` への `Authorization` にする(v0.3 10.3)。
CHAT_AUTHORIZATION_HEADER = "X-Loreley-Chat-Authorization"


def create_internal_auth_app(*, gate: AccessGate) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)

    @app.get("/chat-credential")
    async def issue_chat_credential(request: Request) -> Response:
        """認証できないときも 204 で、ヘッダーを付けない。"""
        reject_unknown_query(request)
        credential = await gate.issue_chat_credential(request)
        headers = (
            {} if credential is None else {CHAT_AUTHORIZATION_HEADER: f"Bearer {credential.token}"}
        )
        return Response(status_code=HTTPStatus.NO_CONTENT, headers=headers)

    @app.get("/delegated-credential")
    async def check_delegated_credential(request: Request) -> Response:
        reject_unknown_query(request)
        await gate.authenticate_delegated(request)
        return Response(status_code=HTTPStatus.NO_CONTENT)

    return app
