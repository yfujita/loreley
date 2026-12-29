"""guard を通さずにサブアプリを直接試すための、`Principal` と、それを置く ASGI の層。"""

from starlette.types import ASGIApp, Receive, Scope, Send

from loreley_api.common.access import (
    MISSING_REGISTRATION_ID,
    PRINCIPAL_STATE_KEY,
    AllSources,
    GrantedSources,
    Principal,
    Role,
    SourceGrant,
)

ADMIN_PRINCIPAL = Principal(
    username="admin",
    role=Role.ADMIN,
    password_change_required=False,
    source_access=AllSources(),
)


def granted(*source_ids: str, registration_id: str = MISSING_REGISTRATION_ID) -> GrantedSources:
    """同じ `registration_id` で付けた権限。既定は、この項目を持たないデータソースに一致する。"""
    return GrantedSources(
        frozenset(SourceGrant(source_id, registration_id) for source_id in source_ids)
    )


def selected_principal(
    *source_ids: str, registration_id: str = MISSING_REGISTRATION_ID
) -> Principal:
    """列挙したデータソースの権限だけを持つ利用者。"""
    return Principal(
        username="tanaka",
        role=Role.USER,
        password_change_required=False,
        source_access=granted(*source_ids, registration_id=registration_id),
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
