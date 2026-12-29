"""guard を通さずにサブアプリを直接試すための、`Principal` と、それを置く ASGI の層。"""

from starlette.types import ASGIApp, Receive, Scope, Send

from loreley_api.common.access import (
    PRINCIPAL_STATE_KEY,
    AllSources,
    Principal,
    Role,
    SelectedSources,
)

ADMIN_PRINCIPAL = Principal(
    username="admin",
    role=Role.ADMIN,
    password_change_required=False,
    source_access=AllSources(),
)


def selected_principal(*source_ids: str) -> Principal:
    """列挙したデータソースだけを閲覧できる利用者。"""
    return Principal(
        username="tanaka",
        role=Role.USER,
        password_change_required=False,
        source_access=SelectedSources(frozenset(source_ids)),
    )


class PrincipalLayer:
    """すべての HTTP 要求に `principal` を置いて、内側のアプリに渡す。"""

    def __init__(self, app: ASGIApp, principal: Principal = ADMIN_PRINCIPAL) -> None:
        self._app = app
        self._principal = principal

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            # `scope` を複製すると、外側のアクセスログがルートを読めない(guard も複製しない)。
            scope.setdefault("state", {})[PRINCIPAL_STATE_KEY] = self._principal
        await self._app(scope, receive, send)
