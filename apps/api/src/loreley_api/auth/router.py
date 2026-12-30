"""Auth API の EP(AU-01〜08。認証・認可設計書 6 章)。AU-10・AU-11 は `internal.py`。

各 EP は、資格情報の確認 → 入力の検査 → `identity` の呼び出しの順に処理する。Origin と初期
セットアップは、サブアプリを包む guard が先に調べている。
"""

from functools import partial

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

from loreley_api.auth import errors
from loreley_api.auth.errors import identity_errors_as_api_errors
from loreley_api.auth.guard import AccessGate
from loreley_api.auth.request_input import (
    login_violations,
    password_change_violations,
    read_body,
    read_token_id,
    read_verify_view,
    reject_unknown_query,
    token_issue_violations,
)
from loreley_api.auth.schemas import (
    ApiTokenItem,
    ApiTokenListResponse,
    IssuedApiTokenResponse,
    LoginRequest,
    MeResponse,
    PasswordChangeRequest,
    TokenIssueRequest,
)
from loreley_api.common.access import Principal
from loreley_api.common.concurrency import CATEGORY_AUTH, CATEGORY_PASSWORD_HASH, BlockingRunner
from loreley_api.common.http.errors import ApiError, error_response
from loreley_api.common.timestamps import format_instant
from loreley_api.identity import (
    ApiTokenInfo,
    ApiTokenService,
    Authentication,
    SessionIssueFailedError,
    SessionService,
)


def _to_me(principal: Principal) -> MeResponse:
    return MeResponse(
        username=principal.username,
        role=principal.role,
        password_change_required=principal.password_change_required,
        is_guest=principal.is_guest,
    )


def _to_token_item(info: ApiTokenInfo) -> ApiTokenItem:
    return ApiTokenItem(
        token_id=info.token_id,
        name=info.name,
        created_at=format_instant(info.created_at),
        expires_at=format_instant(info.expires_at),
    )


def create_auth_router(
    *,
    gate: AccessGate,
    sessions: SessionService,
    api_tokens: ApiTokenService,
    runner: BlockingRunner,
) -> APIRouter:
    router = APIRouter()

    async def authenticate_ready_session(request: Request) -> Authentication:
        """パスワードの変更が済んだセッション(API トークンの EP)。"""
        authentication = await gate.authenticate_session(request)
        gate.require_password_changed(authentication.principal)
        return authentication

    @router.post("/login")
    async def login(request: Request, response: Response) -> MeResponse:
        reject_unknown_query(request)
        body = await read_body(request, LoginRequest, login_violations)
        with identity_errors_as_api_errors():
            session = await runner.run(
                CATEGORY_PASSWORD_HASH,
                partial(
                    sessions.login,
                    body.username,
                    body.password,
                    previous_token=gate.cookie.token_of(request),
                ),
            )
        gate.cookie.attach(response, session.token)
        return _to_me(session.principal)

    @router.post("/logout", status_code=204)
    async def logout(request: Request) -> Response:
        reject_unknown_query(request)
        # 削除に失敗したら Cookie を残す(サーバー側で有効なまま、ログアウトできたように見せない)。
        with identity_errors_as_api_errors():
            await runner.run(CATEGORY_AUTH, sessions.logout, gate.cookie.token_of(request))
        response = Response(status_code=204)
        gate.cookie.clear(response)
        return response

    @router.get("/me")
    async def fetch_me(request: Request) -> MeResponse:
        try:
            principal = await gate.authenticate_viewer(request)
        except ApiError as error:
            if error.status_code != 401:
                raise
            # ログイン画面が「ログインせずに使う」を出すかを判断する。
            guest_available = await gate.is_guest_available()
            raise errors.unauthenticated(guest_available=guest_available) from None
        reject_unknown_query(request)
        return _to_me(principal)

    @router.put("/password", response_model=MeResponse)
    async def change_password(request: Request, response: Response) -> MeResponse | JSONResponse:
        authentication = await gate.authenticate_session(request)
        reject_unknown_query(request)
        body = await read_body(
            request,
            PasswordChangeRequest,
            password_change_violations(authentication.principal.username),
        )
        with identity_errors_as_api_errors():
            try:
                session = await runner.run(
                    CATEGORY_PASSWORD_HASH,
                    partial(
                        sessions.change_password,
                        authentication,
                        current_password=body.current_password,
                        new_password=body.new_password,
                    ),
                )
            except SessionIssueFailedError:
                # パスワードは変わっていて、今のセッションは使えないので、Cookie を消す。
                failure = errors.unavailable()
                error = error_response(
                    failure.status_code, failure.code, failure.message, retryable=failure.retryable
                )
                gate.cookie.clear(error)
                return error
        gate.cookie.attach(response, session.token)
        return _to_me(session.principal)

    @router.get("/tokens")
    async def list_api_tokens(request: Request) -> ApiTokenListResponse:
        authentication = await authenticate_ready_session(request)
        reject_unknown_query(request)
        with identity_errors_as_api_errors():
            tokens = await runner.run(CATEGORY_AUTH, api_tokens.list_tokens, authentication)
        return ApiTokenListResponse(items=[_to_token_item(info) for info in tokens])

    @router.post("/tokens", status_code=201)
    async def issue_api_token(request: Request) -> IssuedApiTokenResponse:
        authentication = await authenticate_ready_session(request)
        reject_unknown_query(request)
        body = await read_body(request, TokenIssueRequest, token_issue_violations)
        with identity_errors_as_api_errors():
            issued = await runner.run(
                CATEGORY_AUTH,
                partial(
                    api_tokens.issue_token,
                    authentication,
                    name=body.name,
                    expires_in_days=body.expires_in_days,
                ),
            )
        return IssuedApiTokenResponse(
            token=issued.token, **_to_token_item(issued.info).model_dump()
        )

    @router.delete("/tokens/{token_id}", status_code=204)
    async def revoke_api_token(request: Request, token_id: str) -> Response:
        authentication = await authenticate_ready_session(request)
        reject_unknown_query(request)
        valid_token_id = read_token_id(token_id)
        with identity_errors_as_api_errors():
            await runner.run(CATEGORY_AUTH, api_tokens.revoke_token, authentication, valid_token_id)
        return Response(status_code=204)

    @router.get("/verify", status_code=204)
    async def verify_view_access(request: Request) -> Response:
        """nginx の `auth_request` 用。2xx・401・403 以外は、nginx では失敗になる。"""
        # guest を認めるのは `view=user` だけ。guest の Admin View は、403 ではなくログイン画面へ
        # 移すので 401 にする。
        if request.query_params.get("view") == "user":
            principal = await gate.authenticate_viewer(request)
        else:
            principal = (await gate.authenticate_session(request)).principal
        view = read_verify_view(request)
        # 要変更を 401 にするのは、ログイン画面に移して、そこから変更画面を出すため。
        if principal.password_change_required:
            raise errors.unauthenticated()
        if view == "admin":
            gate.require_admin(principal)
        return Response(status_code=204)

    return router
