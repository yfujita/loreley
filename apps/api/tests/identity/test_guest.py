"""組み込みの guest の有効判定・代理資格情報・使えない操作・管理(認証・認可設計書 v0.2)。"""

import re
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from loreley_api.common.access import AllSources, GrantedSources, Role
from loreley_api.identity import (
    CannotModifyGuestError,
    CredentialKind,
    GuestRoleNotAllowedError,
    IdentityServices,
    InvalidCredentialsError,
    StoreUnavailableError,
    UserAccount,
    build_identity_services,
    guest_credentials,
)
from loreley_api.identity.tokens import (
    credential_id_of,
    generate_api_token,
    generate_guest_token,
    generate_session_token,
)
from loreley_api.infrastructure.auth_store import CredentialRecord, GuestSettings
from tests.fakes.clock import FixedClock
from tests.fakes.fake_password_hasher import FakePasswordHasher
from tests.fakes.guests import GUEST, guest_record
from tests.fakes.in_memory_auth_store import InMemoryAuthStore
from tests.fakes.principals import granted
from tests.identity.conftest import World
from tests.log_records import server_side_text


def services_of(store: InMemoryAuthStore, *, is_public: bool) -> IdentityServices:
    return build_identity_services(
        store=store,
        clock=FixedClock(),
        initial_admin_password=None,
        is_public=is_public,
        hasher=FakePasswordHasher(),
    )


# --- 有効判定と `Principal`(4.1・5.3) ---


@pytest.mark.parametrize(
    ("is_public", "enabled", "public_allowed", "is_usable"),
    [
        (False, True, False, True),
        (False, True, True, True),
        (False, False, False, False),
        (True, True, True, True),
        (True, True, False, False),
        (True, False, True, False),
    ],
)
def test_the_guest_is_usable_when_enabled_and_allowed_in_this_configuration(
    is_public: bool, enabled: bool, public_allowed: bool, is_usable: bool
) -> None:
    store = InMemoryAuthStore()
    store.put_user(guest_record(enabled=enabled, public_allowed=public_allowed))

    principal = services_of(store, is_public=is_public).guest_access.fetch_principal()

    assert (principal is not None) is is_usable


def test_the_principal_of_the_guest_has_the_saved_permissions(world: World) -> None:
    world.store.put_user(guest_record(source_access=granted("docs")))

    principal = world.services.guest_access.fetch_principal()

    assert (principal.username, principal.role, principal.is_guest) == ("guest", Role.USER, True)
    assert principal.password_change_required is False
    assert principal.source_access == granted("docs")


def test_there_is_no_guest_without_a_built_in_guest_document(world: World) -> None:
    assert world.services.guest_access.fetch_principal() is None

    world.add_user("guest")
    assert world.services.guest_access.fetch_principal() is None


def test_a_broken_guest_document_is_the_same_as_a_disabled_guest(world: World) -> None:
    world.store.put_user(guest_record())
    world.store.broken_users.add(GUEST)

    assert world.services.guest_access.fetch_principal() is None


def test_an_unreadable_store_is_not_taken_as_disabled(world: World) -> None:
    world.store.put_user(guest_record())
    world.store.failing.add("get_user")

    with pytest.raises(StoreUnavailableError):
        world.services.guest_access.fetch_principal()


# --- guest は資格情報を持たない ---


@pytest.mark.parametrize("password", ["!", "", "correct-horse-battery"])
def test_nobody_can_log_in_as_the_built_in_guest(world: World, password: str) -> None:
    world.store.put_user(guest_record())

    with pytest.raises(InvalidCredentialsError):
        world.services.sessions.login("guest", password)

    # 固定値のハッシュは照合に渡さず、ダミーを照合する。
    assert world.hasher.verified == [None]


def test_a_user_with_the_same_name_can_still_log_in(world: World) -> None:
    world.add_user("guest")

    assert world.login("guest").principal.is_guest is False


@pytest.mark.parametrize("kind", list(CredentialKind))
def test_a_stored_credential_of_the_guest_is_refused(world: World, kind: CredentialKind) -> None:
    record = world.store.put_user(guest_record()).record
    is_api_token = kind is CredentialKind.API_TOKEN
    token = generate_api_token() if is_api_token else generate_session_token()
    world.store.credentials[credential_id_of(token)] = CredentialRecord(
        kind=kind,
        username=GUEST,
        auth_version=record.auth_version,
        created_at=world.clock.now(),
        expires_at=world.clock.now().replace(year=2100),
        token_id="id" if is_api_token else None,
        name="cli" if is_api_token else None,
    )

    assert world.authenticate(token) is None


# --- 代理資格情報(13.1) ---


def test_a_guest_credential_lasts_for_an_hour(world: World) -> None:
    credentials = world.services.guest_credentials
    issued = credentials.issue()

    assert re.fullmatch(r"[A-Za-z0-9_-]{43}", issued.token)
    assert (issued.expires_at - world.clock.now()).total_seconds() == 3600
    world.clock.advance(seconds=3599)
    assert credentials.is_issued(issued.token)
    world.clock.advance(seconds=1)
    assert not credentials.is_issued(issued.token)


def test_the_same_value_is_returned_while_half_an_hour_remains(world: World) -> None:
    credentials = world.services.guest_credentials
    first = credentials.issue()

    world.clock.advance(seconds=1800)
    assert credentials.issue() == first

    world.clock.advance(seconds=1)
    second = credentials.issue()
    assert second.token != first.token
    # 切り替えた後も、前の値は期限まで使える。
    assert credentials.is_issued(first.token)
    assert credentials.is_issued(second.token)
    world.clock.advance(seconds=1799)
    assert not credentials.is_issued(first.token)
    assert credentials.is_issued(second.token)


def test_concurrent_requests_get_one_value(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    def generate_slowly() -> str:
        # 値がないと確かめてから覚えるまでを延ばし、ロックがなければ重ねて作られるようにする。
        time.sleep(0.05)
        return generate_guest_token()

    monkeypatch.setattr(guest_credentials, "generate_guest_token", generate_slowly)
    credentials = world.services.guest_credentials

    with ThreadPoolExecutor(max_workers=8) as executor:
        issued = list(executor.map(lambda _: credentials.issue(), range(64)))

    assert len({credential.token for credential in issued}) == 1


@pytest.mark.parametrize("token", ["", "short", "A" * 43, "lrly_" + "A" * 43])
def test_a_value_that_was_not_issued_is_not_a_guest_credential(world: World, token: str) -> None:
    world.services.guest_credentials.issue()

    assert not world.services.guest_credentials.is_issued(token)


def test_the_value_of_a_guest_credential_is_not_logged_or_stored(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("DEBUG")

    issued = world.services.guest_credentials.issue()

    assert "guest credential issued" in server_side_text(caplog.records)
    assert issued.token not in server_side_text(caplog.records)
    assert issued.token not in repr(issued)
    assert world.store.calls == []


# --- 管理(7 章) ---


def save_guest(services: IdentityServices, *, enabled: bool, role: Role = Role.USER) -> UserAccount:
    current = services.users.get_user(GUEST)
    return services.users.update_user(
        GUEST,
        acting_username="admin",
        role=role,
        enabled=enabled,
        source_access=AllSources(),
        expected_version=current.version,
    )


@pytest.mark.parametrize(
    ("is_public", "enabled", "saved_public_allowed"),
    [
        (True, True, True),
        (True, False, False),
        (False, True, False),
        (False, False, False),
    ],
)
def test_the_permission_to_publish_is_given_only_by_enabling_in_a_public_origin(
    is_public: bool, enabled: bool, saved_public_allowed: bool
) -> None:
    store = InMemoryAuthStore()
    store.put_user(guest_record(public_allowed=True))

    account = save_guest(services_of(store, is_public=is_public), enabled=enabled)

    record = store.users[GUEST].record
    assert (record.enabled, record.guest) == (enabled, GuestSettings(saved_public_allowed))
    assert (account.enabled, account.needs_public_approval) == (enabled, False)


def state_of(store: InMemoryAuthStore, *, is_public: bool) -> tuple[bool, bool]:
    account = services_of(store, is_public=is_public).users.get_user(GUEST)
    return account.enabled, account.needs_public_approval


def test_switching_a_local_guest_to_a_public_origin_disables_it_without_rewriting() -> None:
    store = InMemoryAuthStore()
    existing = store.put_user(guest_record())

    assert state_of(store, is_public=True) == (False, True)
    assert services_of(store, is_public=True).guest_access.fetch_principal() is None
    assert store.users[GUEST] == existing


def test_an_allowed_guest_stays_enabled_across_configurations_until_saved_locally() -> None:
    store = InMemoryAuthStore()
    store.put_user(guest_record())
    public = services_of(store, is_public=True)
    local = services_of(store, is_public=False)

    save_guest(public, enabled=True)
    assert state_of(store, is_public=False) == (True, False)
    assert state_of(store, is_public=True) == (True, False)

    # 閲覧範囲だけの変更でも、ローカル構成で保存すると許可は取り消される。
    save_guest(local, enabled=True)
    assert state_of(store, is_public=True) == (False, True)


def test_a_guest_waiting_for_approval_is_enabled_in_the_local_configuration() -> None:
    store = InMemoryAuthStore()
    store.put_user(guest_record(public_allowed=False))

    assert state_of(store, is_public=True) == (False, True)
    assert state_of(store, is_public=False) == (True, False)


def test_a_disabled_guest_does_not_wait_for_approval() -> None:
    store = InMemoryAuthStore()
    store.put_user(guest_record(enabled=False))

    assert state_of(store, is_public=True) == (False, False)


def test_the_role_of_the_guest_cannot_be_changed(world: World) -> None:
    existing = world.store.put_user(guest_record())

    with pytest.raises(GuestRoleNotAllowedError):
        save_guest(world.services, enabled=True, role=Role.ADMIN)

    assert world.store.users[GUEST] == existing


def test_the_guest_has_no_password_to_set(world: World) -> None:
    existing = world.store.put_user(guest_record())

    with pytest.raises(CannotModifyGuestError):
        world.services.users.set_temporary_password(
            GUEST, password="temporary-password", acting_username="admin"
        )

    assert world.store.users[GUEST] == existing


def test_a_user_with_the_same_name_is_managed_like_any_other_user(world: World) -> None:
    world.add_user("guest", source_access=GrantedSources(frozenset()))

    account = save_guest(world.services, enabled=True, role=Role.ADMIN)
    reset = world.services.users.set_temporary_password(
        GUEST, password="temporary-password", acting_username="admin"
    )

    assert (account.is_guest, account.role, account.needs_public_approval) == (
        False,
        Role.ADMIN,
        False,
    )
    assert reset.password_change_required
    assert world.store.users[GUEST].record.guest is None
