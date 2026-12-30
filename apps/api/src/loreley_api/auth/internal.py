"""compose の内部ネットワーク向けのサブアプリ(`/internal/auth/v1`。認証・認可設計書 v0.2 13.1)。

EP は、guest の代理資格情報の発行(AU-09)だけ。認証はしない: 受け取れる権限が、資格情報なしの
Search API と同じため。**ここに EP を足すと、内部ネットワークから誰でも呼べる**。
`/api/` の外に置くので、`web`(nginx)は中継しない。OpenAPI は作らない。
"""

from fastapi import FastAPI, Request

from loreley_api.auth.guard import AccessGate
from loreley_api.auth.request_input import reject_unknown_query
from loreley_api.auth.schemas import GuestCredentialResponse
from loreley_api.common.timestamps import format_instant

# 外側のアプリがサブアプリをマウントする位置。
INTERNAL_AUTH_API_PREFIX = "/internal/auth/v1"


def create_internal_auth_app(*, gate: AccessGate) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)

    @app.post("/guest-credential")
    async def issue_guest_credential(request: Request) -> GuestCredentialResponse:
        """guest が有効でなければ 401。"""
        reject_unknown_query(request)
        credential = await gate.issue_guest_credential()
        return GuestCredentialResponse(
            token=credential.token, expires_at=format_instant(credential.expires_at)
        )

    return app
