"""認証・認可の判定と、サブアプリ全体を包む ASGI の層(認証・認可設計書 5.3・5.4)。

ルートごとではなくサブアプリを包むので、ルートの追加漏れ・未定義のパス・OpenAPI JSON にも効く。
Auth API は EP ごとに条件が違うため、層では Origin と初期セットアップだけを調べ、資格情報は
ハンドラが `AccessGate` に確かめさせる。

資格情報が「なし」の要求は組み込みの guest になりうる(v0.2 5.3)。guest を認めるのは、明示した
経路(Search API・`me`・`verify?view=user`・代理トークンの発行)だけ。「不正」な資格情報は guest に
落とさず 401 にする。

`chat`・`mcp` にはセッションを渡さず、代理トークンを渡す(v0.3 13.1)。Search API が Bearer で
受けるのは、API トークンと代理トークンだけ。
"""

import logging
from collections.abc import Awaitable, Callable, Collection
from functools import partial
from http import HTTPStatus

from starlette.datastructures import MutableHeaders
from starlette.requests import HTTPConnection
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from loreley_api.auth import errors
from loreley_api.auth.cookies import SessionCookie
from loreley_api.auth.origin import WRITE_METHODS, is_allowed_origin
from loreley_api.common.access import PRINCIPAL_STATE_KEY, Principal, Role
from loreley_api.common.concurrency import CATEGORY_AUTH, BlockingRunner
from loreley_api.common.http.errors import (
    ApiError,
    error_response,
    internal_error_response,
    log_unexpected_error,
)
from loreley_api.identity import (
    Authentication,
    Authenticator,
    CredentialKind,
    DelegatedCredential,
    DelegatedCredentials,
    Delegation,
    GuestAccess,
    SetupState,
    StoreUnavailableError,
)

logger = logging.getLogger(__name__)

SESSION_ONLY: frozenset[CredentialKind] = frozenset({CredentialKind.SESSION})
API_TOKEN_ONLY: frozenset[CredentialKind] = frozenset({CredentialKind.API_TOKEN})
# 画面が、持ち主と違う利用者の結果を捨てるための目印。権限の判定には使わない。
GUEST_MARK_HEADER = "X-Loreley-Guest"

# 要求を通せないときは `ApiError` を送出する。
RequestCheck = Callable[[HTTPConnection], Awaitable[None]]


class GuardLayer:
    """`check` を通った要求だけを内側のアプリに渡す。

    例外ハンドラより外側で動くので、`ApiError` はここで応答にする。
    """

    def __init__(self, app: ASGIApp, check: RequestCheck) -> None:
        self._app = app
        self._check = check

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await self._app(scope, receive, send)
            return
        if scope["type"] != "http":
            # WebSocket のルートはない。検査できない接続は通さない。
            await send({"type": "websocket.close", "code": 1008})
            return
        try:
            await self._check(HTTPConnection(scope))
        except ApiError as error:
            response = error_response(
                error.status_code,
                error.code,
                error.message,
                retryable=error.retryable,
                headers=error.headers,
            )
            await response(scope, receive, send)
            return
        await self._app(scope, receive, send)


class GuestMarkLayer:
    """guard を通った要求の応答に、ステータスによらず `X-Loreley-Guest` を付ける。

    guard の内側に置くので、guard が断った応答には付かない。
    """

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        mark = "1" if scope["state"][PRINCIPAL_STATE_KEY].is_guest else "0"
        is_started = False

        async def send_marked(message: Message) -> None:
            nonlocal is_started
            if message["type"] == "http.response.start":
                is_started = True
                MutableHeaders(scope=message)[GUEST_MARK_HEADER] = mark
            await send(message)

        try:
            await self._app(scope, receive, send_marked)
        except Exception as error:
            if is_started:
                raise
            # 外側の middleware に 500 を任せると目印が付かないので、ここで同じ応答にする。
            log_unexpected_error(error)
            await internal_error_response()(scope, receive, send_marked)


class AccessGate:
    """要求を通してよいかの判定。失敗は `ApiError` で、許可に倒す経路はない。"""

    def __init__(
        self,
        *,
        setup_state: SetupState,
        authenticator: Authenticator,
        guest_access: GuestAccess,
        delegated_credentials: DelegatedCredentials,
        runner: BlockingRunner,
        public_origin: str | None,
    ) -> None:
        self._setup_state = setup_state
        self._authenticator = authenticator
        self._guest_access = guest_access
        self._delegated_credentials = delegated_credentials
        self._runner = runner
        self._public_origin = public_origin
        self.cookie = SessionCookie(is_public=public_origin is not None)

    def guard_auth_api(self, app: ASGIApp) -> ASGIApp:
        return GuardLayer(app, self._check_auth_request)

    def guard_admin_api(self, app: ASGIApp) -> ASGIApp:
        return GuardLayer(app, self._check_admin_request)

    def guard_search_api(self, app: ASGIApp) -> ASGIApp:
        return GuardLayer(GuestMarkLayer(app), self._check_search_request)

    async def authenticate_session(self, connection: HTTPConnection) -> Authentication:
        """Cookie のセッション(Auth・Admin API が受ける唯一の資格情報)。要変更は調べない。"""
        return await self._authenticate(self.cookie.token_of(connection), SESSION_ONLY)

    async def authenticate_viewer(self, connection: HTTPConnection) -> Principal:
        """guest も認める経路の判定。Cookie のセッションか、資格情報が「なし」なら guest。

        要変更は調べない。
        """
        if self._is_anonymous(connection):
            return await self._require_guest()
        return (await self.authenticate_session(connection)).principal

    async def is_guest_available(self) -> bool:
        """資格情報を消せば guest として使えるか。読めなければ `False`(401 を 503 にしない)。"""
        try:
            return await self._fetch_guest() is not None
        except StoreUnavailableError:
            return False

    async def issue_chat_credential(self, connection: HTTPConnection) -> DelegatedCredential | None:
        """`chat` に渡す代理トークン。Cookie のセッションか、資格情報が「なし」なら guest の代理。

        要変更は調べない(`chat` が 403 を返せるように発行し、使うときに断る)。認証できなければ
        `None`: 401 はここで返さず `chat` に返させ、`chat` の検査の順と JSON のエラーを保つ。
        """
        try:
            if self._is_anonymous(connection):
                await self._require_guest()
                session_id = None
            else:
                session_id = (await self.authenticate_session(connection)).credential_id
        except ApiError as error:
            if error.status_code != HTTPStatus.UNAUTHORIZED:
                raise
            return None
        return self._delegated_credentials.issue(session_id)

    async def authenticate_delegated(self, connection: HTTPConnection) -> Principal:
        """Bearer の代理トークンが使えることを確かめる。ほかの資格情報は 401。"""
        self._require_setup_complete()
        bearer_token = _bearer_token_of(connection)
        delegation = (
            None if bearer_token is None else self._delegated_credentials.find(bearer_token)
        )
        if delegation is None:
            raise errors.unauthenticated()
        principal = await self._authenticate_delegation(delegation)
        self.require_password_changed(principal)
        return principal

    def require_password_changed(self, principal: Principal) -> None:
        if principal.password_change_required:
            raise errors.password_change_required()

    def require_admin(self, principal: Principal) -> None:
        if principal.role is not Role.ADMIN:
            logger.info("access denied: code=forbidden username=%s", principal.username)
            raise errors.forbidden()

    async def _check_auth_request(self, connection: HTTPConnection) -> None:
        self._require_allowed_origin(connection)
        self._require_setup_complete()

    async def _check_admin_request(self, connection: HTTPConnection) -> None:
        self._require_allowed_origin(connection)
        authentication = await self.authenticate_session(connection)
        self.require_password_changed(authentication.principal)
        self.require_admin(authentication.principal)
        _set_principal(connection, authentication.principal)

    async def _check_search_request(self, connection: HTTPConnection) -> None:
        bearer_token = _bearer_token_of(connection)
        if bearer_token is None:
            # ブラウザが自動で送る Cookie だけが、CSRF の対象になる。
            self._require_allowed_origin(connection)
            principal = await self.authenticate_viewer(connection)
        else:
            # Bearer があるときは、失敗しても Cookie にも guest にも落とさない。
            principal = await self._authenticate_bearer(bearer_token)
        self.require_password_changed(principal)
        _set_principal(connection, principal)

    async def _authenticate_bearer(self, bearer_token: str) -> Principal:
        delegation = self._delegated_credentials.find(bearer_token)
        if delegation is not None:
            return await self._authenticate_delegation(delegation)
        return (await self._authenticate(bearer_token, API_TOKEN_ONLY)).principal

    async def _authenticate_delegation(self, delegation: Delegation) -> Principal:
        """代理トークンの元を読み直す。失効と権限の変更が、次の要求から効く。"""
        if delegation.session_id is None:
            return await self._require_guest()
        self._require_setup_complete()
        authentication = await self._verify(
            partial(
                self._authenticator.authenticate_by_id,
                delegation.session_id,
                accepted_kinds=SESSION_ONLY,
            )
        )
        return authentication.principal

    def _require_allowed_origin(self, connection: HTTPConnection) -> None:
        if connection.scope["method"] not in WRITE_METHODS:
            return
        if not is_allowed_origin(connection.headers, self._public_origin):
            logger.info("access denied: code=origin_not_allowed")
            raise errors.origin_not_allowed()

    def _is_anonymous(self, connection: HTTPConnection) -> bool:
        """資格情報が「なし」か。現在の構成の名前の Cookie は、値が空でも「あり」。"""
        return self.cookie.token_of(connection) is None and _bearer_token_of(connection) is None

    async def _require_guest(self) -> Principal:
        self._require_setup_complete()
        try:
            principal = await self._fetch_guest()
        except StoreUnavailableError:
            raise errors.unavailable() from None
        if principal is None:
            raise errors.unauthenticated()
        return principal

    async def _fetch_guest(self) -> Principal | None:
        return await self._runner.run(CATEGORY_AUTH, self._guest_access.fetch_principal)

    def _require_setup_complete(self) -> None:
        if not self._setup_state.is_complete():
            raise errors.setup_incomplete()

    async def _authenticate(
        self, token: str | None, accepted_kinds: Collection[CredentialKind]
    ) -> Authentication:
        self._require_setup_complete()
        if token is None:
            raise errors.unauthenticated()
        return await self._verify(
            partial(self._authenticator.authenticate, token, accepted_kinds=accepted_kinds)
        )

    async def _verify(self, authenticate: Callable[[], Authentication | None]) -> Authentication:
        try:
            authentication = await self._runner.run(CATEGORY_AUTH, authenticate)
        except StoreUnavailableError:
            raise errors.unavailable() from None
        if authentication is None:
            raise errors.unauthenticated()
        return authentication


def _bearer_token_of(connection: HTTPConnection) -> str | None:
    """`Authorization: Bearer` の値。ほかの方式は無視する(`None`)。"""
    scheme, _, token = connection.headers.get("authorization", "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" else None


def _set_principal(connection: HTTPConnection, principal: Principal) -> None:
    # `scope` は写さずに書き足す。写すと、ルーターが `scope` に入れるルートが外側の
    # アクセスログに届かなくなる。
    connection.scope.setdefault("state", {})[PRINCIPAL_STATE_KEY] = principal
