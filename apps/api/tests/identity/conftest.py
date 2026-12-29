from dataclasses import dataclass

import pytest

from loreley_api.common.access import AllSources, GrantedSourceAccess, Role
from loreley_api.common.identifiers import Username
from loreley_api.identity import Authentication, IdentityServices, build_identity_services
from loreley_api.identity.users import new_user_record
from loreley_api.infrastructure.auth_store import CredentialKind, UserRecord
from tests.fakes.clock import FixedClock
from tests.fakes.fake_password_hasher import FakePasswordHasher
from tests.fakes.in_memory_auth_store import InMemoryAuthStore

PASSWORD = "correct-horse-battery"


@dataclass
class World:
    store: InMemoryAuthStore
    clock: FixedClock
    hasher: FakePasswordHasher
    services: IdentityServices

    def add_user(
        self,
        username: str,
        *,
        password: str = PASSWORD,
        role: Role = Role.USER,
        source_access: GrantedSourceAccess | None = None,
        **changes: object,
    ) -> UserRecord:
        """既定は、パスワードの変更が済んだ有効な利用者。`changes` は `UserRecord` の項目。"""
        record = new_user_record(
            Username(username),
            password_hash=self.hasher.hash(password),
            role=role,
            source_access=source_access or AllSources(),
            now=self.clock.now(),
        )
        fields = {**record.__dict__, "password_change_required": False, **changes}
        return self.store.put_user(UserRecord(**fields)).record

    def user(self, username: str) -> UserRecord:
        return self.store.users[Username(username)].record

    def authenticate(self, token: str) -> Authentication | None:
        return self.services.authenticator.authenticate(token, accepted_kinds=set(CredentialKind))

    def login(self, username: str = "tanaka", password: str = PASSWORD) -> Authentication:
        session = self.services.sessions.login(username, password)
        authentication = self.authenticate(session.token)
        assert authentication is not None
        return authentication


@pytest.fixture
def world() -> World:
    store = InMemoryAuthStore()
    clock = FixedClock()
    hasher = FakePasswordHasher()
    services = build_identity_services(
        store=store, clock=clock, initial_admin_password=None, is_public=False, hasher=hasher
    )
    return World(store, clock, hasher, services)
