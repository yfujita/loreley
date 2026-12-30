"""`build_app` で組み立てた全体のアプリを、ログイン済みの管理者として試すための準備。

利用者と資格情報の保存先だけをメモリ上のものに差し替え、認証・認可は本物を通す。
"""

import dataclasses
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from loreley_api import main as main_module
from loreley_api.common.access import AllSources, Role
from loreley_api.common.identifiers import Username
from loreley_api.config import ApiConfig
from loreley_api.identity.tokens import (
    credential_id_of,
    generate_api_token,
    generate_session_token,
)
from loreley_api.identity.users import new_user_record
from loreley_api.infrastructure.auth_store import CredentialKind, CredentialRecord
from tests.api_config import make_api_config
from tests.fakes.fake_password_hasher import FakePasswordHasher
from tests.fakes.guests import guest_record
from tests.fakes.in_memory_auth_store import InMemoryAuthStore

LOCAL_ORIGIN = "http://127.0.0.1"


@dataclass
class SignedInApp:
    store: InMemoryAuthStore
    session: str

    def put_guest(self, *, enabled: bool) -> None:
        self.store.put_user(guest_record(enabled=enabled))

    def build(self, config: ApiConfig | None = None) -> FastAPI:
        return main_module.build_app(config or make_api_config())

    def client(self, app: FastAPI) -> TestClient:
        """管理者のセッションの Cookie と `Origin` を付けるクライアント。"""
        client = self.anonymous_client(app)
        client.headers["Cookie"] = f"loreley_session={self.session}"
        return client

    def anonymous_client(self, app: FastAPI) -> TestClient:
        return TestClient(app, base_url=LOCAL_ORIGIN, headers={"Origin": LOCAL_ORIGIN})

    def issue_token(self, kind: str) -> str:
        credential_kind = CredentialKind(kind)
        is_api_token = credential_kind is CredentialKind.API_TOKEN
        token = generate_api_token() if is_api_token else generate_session_token()
        _store_credential(self.store, token, credential_kind)
        return token


def _store_credential(store: InMemoryAuthStore, token: str, kind: CredentialKind) -> None:
    username = Username("admin")
    now = datetime.now(UTC)
    store.credentials[credential_id_of(token)] = CredentialRecord(
        kind=kind,
        username=username,
        auth_version=store.users[username].record.auth_version,
        created_at=now,
        expires_at=now + timedelta(hours=1),
    )


def install_signed_in_app(monkeypatch: pytest.MonkeyPatch) -> SignedInApp:
    """以後の `build_app` は、管理者 `admin` がいるメモリ上の保存先を使い、初期セットアップ済み。"""
    store = InMemoryAuthStore()
    hasher = FakePasswordHasher()
    admin = new_user_record(
        Username("admin"),
        password_hash=hasher.hash("correct-horse-battery"),
        role=Role.ADMIN,
        source_access=AllSources(),
        now=datetime.now(UTC),
    )
    store.put_user(dataclasses.replace(admin, password_change_required=False))
    session = generate_session_token()
    _store_credential(store, session, CredentialKind.SESSION)

    build_identity_services = main_module.build_identity_services

    def build_ready_services(**kwargs):
        # lifespan を動かさないテストでも、初期セットアップ済みにする。
        services = build_identity_services(**kwargs, hasher=hasher)
        assert services.maintenance.try_complete_setup()
        return services

    monkeypatch.setattr(main_module, "create_auth_store", lambda config, *, ca_certs: store)
    monkeypatch.setattr(main_module, "build_identity_services", build_ready_services)
    return SignedInApp(store, session)
