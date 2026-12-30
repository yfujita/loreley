"""auth のテストの共有フィクスチャ。

保存先とハッシュは偽物で、`identity`・guard・Auth API は本物を使う。Admin API と Search API の
代わりに、guard が置いた `Principal` を返すだけのサブアプリを載せる。
"""

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import timedelta

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from loreley_api.auth import (
    AUTH_API_PREFIX,
    INTERNAL_AUTH_API_PREFIX,
    AccessGate,
    create_auth_app,
    create_internal_auth_app,
)
from loreley_api.common.access import AllSources, Role
from loreley_api.common.concurrency import BlockingRunner
from loreley_api.common.identifiers import Username
from loreley_api.identity import CredentialKind, IdentityServices, build_identity_services
from loreley_api.identity.tokens import (
    credential_id_of,
    generate_api_token,
    generate_session_token,
)
from loreley_api.identity.users import new_user_record
from loreley_api.infrastructure.auth_store import CredentialRecord, UserRecord
from loreley_api.server import SubAppMount, create_app
from tests.fakes.clock import FixedClock
from tests.fakes.fake_password_hasher import FakePasswordHasher
from tests.fakes.guests import guest_record
from tests.fakes.in_memory_auth_store import InMemoryAuthStore

LOCAL_ORIGIN = "http://127.0.0.1:8090"
PUBLIC_ORIGIN = "https://loreley.example.com"
PASSWORD = "correct-horse-battery"
ADMIN_PROBE = "/api/admin/v1/probe"
SEARCH_PROBE = "/api/search/v1/probe"


def _create_probe_app() -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)

    @app.api_route("/probe", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    async def probe(request: Request) -> dict[str, str]:
        principal = request.state.principal
        return {"username": principal.username, "role": principal.role}

    @app.get("/broken")
    async def broken() -> None:
        raise RuntimeError("unexpected")

    return app


@dataclass
class AuthWorld:
    store: InMemoryAuthStore
    clock: FixedClock
    hasher: FakePasswordHasher
    identity: IdentityServices
    app: FastAPI
    public_origin: str | None

    @property
    def origin(self) -> str:
        """この構成で許可される `Origin`(接続先でもある)。"""
        return self.public_origin or LOCAL_ORIGIN

    @property
    def cookie_name(self) -> str:
        return "__Host-loreley_session" if self.public_origin else "loreley_session"

    def add_user(self, username: str, *, role: Role = Role.USER, **changes: object) -> UserRecord:
        """既定は、パスワードの変更が済んだ有効な利用者(パスワードは `PASSWORD`)。"""
        record = new_user_record(
            Username(username),
            password_hash=self.hasher.hash(PASSWORD),
            role=role,
            source_access=AllSources(),
            now=self.clock.now(),
        )
        changed = replace(record, **{"password_change_required": False, **changes})
        return self.store.put_user(changed).record

    def add_guest(self, **changes: object) -> UserRecord:
        """組み込みの guest。既定は有効(公開構成では、許可もある)。"""
        fields = {"public_allowed": self.public_origin is not None, **changes}
        return self.store.put_user(guest_record(**fields)).record

    def user(self, username: str) -> UserRecord:
        return self.store.users[Username(username)].record

    def session_of(self, username: str) -> str:
        return self._issue(username, CredentialKind.SESSION, generate_session_token())

    def api_token_of(self, username: str) -> str:
        return self._issue(username, CredentialKind.API_TOKEN, generate_api_token())

    def client(self) -> TestClient:
        """ブラウザと同じく、接続先と同じ `Origin` を付ける。"""
        return TestClient(self.app, base_url=self.origin, headers={"Origin": self.origin})

    def cookie(self, token: str) -> dict[str, str]:
        """要求に付けるヘッダー。クライアントの Cookie の保存に混ぜない。"""
        return {"Cookie": f"{self.cookie_name}={token}"}

    def _issue(self, username: str, kind: CredentialKind, token: str) -> str:
        is_api_token = kind is CredentialKind.API_TOKEN
        self.store.credentials[credential_id_of(token)] = CredentialRecord(
            kind=kind,
            username=Username(username),
            auth_version=self.user(username).auth_version,
            created_at=self.clock.now(),
            expires_at=self.clock.now() + timedelta(hours=1),
            token_id="7d3a2a52-6f0f-4f0e-9d55-0f6f0a3f9f10" if is_api_token else None,
            name="client" if is_api_token else None,
        )
        return token


def build_world(
    *,
    public_origin: str | None = None,
    is_setup_complete: bool = True,
    runner: BlockingRunner | None = None,
) -> AuthWorld:
    store = InMemoryAuthStore()
    clock = FixedClock()
    hasher = FakePasswordHasher()
    identity = build_identity_services(
        store=store,
        clock=clock,
        initial_admin_password=None,
        is_public=public_origin is not None,
        hasher=hasher,
    )
    if is_setup_complete:
        identity.setup_state.mark_complete()
    runner = runner or BlockingRunner()
    gate = AccessGate(
        setup_state=identity.setup_state,
        authenticator=identity.authenticator,
        guest_access=identity.guest_access,
        delegated_credentials=identity.delegated_credentials,
        runner=runner,
        public_origin=public_origin,
    )
    auth_app = create_auth_app(
        gate=gate, sessions=identity.sessions, api_tokens=identity.api_tokens, runner=runner
    )
    app = create_app(
        mounts=[
            SubAppMount(INTERNAL_AUTH_API_PREFIX, create_internal_auth_app(gate=gate), guard=None),
            SubAppMount(AUTH_API_PREFIX, auth_app, guard=gate.guard_auth_api),
            SubAppMount("/api/admin/v1", _create_probe_app(), guard=gate.guard_admin_api),
            SubAppMount("/api/search/v1", _create_probe_app(), guard=gate.guard_search_api),
        ]
    )
    return AuthWorld(store, clock, hasher, identity, app, public_origin)


@pytest.fixture
def world() -> AuthWorld:
    return build_world()


@pytest.fixture
def make_world() -> Callable[..., AuthWorld]:
    return build_world
