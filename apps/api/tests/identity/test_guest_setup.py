"""初期セットアップの guest の作成(認証・認可設計書 v0.2 8.1 の表・8.4)。

メモリ上の保存先は、実物と同じく、利用者の索引への最初の書き込みの `seq_no` を 0 にする。
"""

import dataclasses

import pytest

from loreley_api.common.access import AllSources, GrantedSources, Role
from loreley_api.common.identifiers import Username
from loreley_api.identity import IdentityMaintenance, SetupState, build_identity_services
from loreley_api.identity.users import new_user_record
from loreley_api.infrastructure.auth_store import (
    DocumentConflictError,
    GuestSettings,
    StoreUnavailableError,
)
from tests.fakes.clock import DEFAULT_NOW, FixedClock
from tests.fakes.fake_password_hasher import FakePasswordHasher
from tests.fakes.guests import GUEST, guest_record
from tests.fakes.in_memory_auth_store import InMemoryAuthStore
from tests.log_records import server_side_text

ADMIN = Username("admin")
STRONG = "a-strong-initial-password"
EMPTY = GrantedSources(frozenset())
UNUSABLE_WARNING = "the built-in guest cannot be set up"

LOCAL = pytest.param(False, id="local")
PUBLIC = pytest.param(True, id="public")


def make_maintenance(store: InMemoryAuthStore, *, is_public: bool = False) -> IdentityMaintenance:
    return IdentityMaintenance(
        store=store,
        hasher=FakePasswordHasher(),
        clock=FixedClock(),
        setup_state=SetupState(),
        initial_admin_password=STRONG,
        is_public=is_public,
    )


def run_setup(store: InMemoryAuthStore, *, is_public: bool = False) -> bool:
    return make_maintenance(store, is_public=is_public).try_complete_setup()


def put_admin(store: InMemoryAuthStore) -> None:
    record = new_user_record(
        ADMIN,
        password_hash=FakePasswordHasher().hash(STRONG),
        role=Role.ADMIN,
        source_access=AllSources(),
        now=DEFAULT_NOW,
    )
    store.put_user(record)


def guest_of(store: InMemoryAuthStore):
    return store.users[GUEST].record


def assert_guest(store: InMemoryAuthStore, *, enabled: bool) -> None:
    """自動で作った guest の 2 つの形: 新規(有効・全部)と、それ以外(無効・なし)。"""
    record = guest_of(store)
    expected_access = AllSources() if enabled else EMPTY
    assert (record.enabled, record.source_access) == (enabled, expected_access)
    assert record.guest == GuestSettings(public_allowed=False)
    assert (record.role, record.password_hash, record.password_change_required) == (
        Role.USER,
        "!",
        False,
    )


def written_order(store: InMemoryAuthStore) -> list[str]:
    """利用者を、最後に書いた順で返す。"""
    return [str(name) for name in sorted(store.users, key=lambda n: store.users[n].version.seq_no)]


def test_row_1_a_new_local_installation_enables_the_guest_before_creating_the_admin() -> None:
    store = InMemoryAuthStore()

    assert run_setup(store)

    assert_guest(store, enabled=True)
    assert written_order(store) == ["guest", "admin"]


def test_row_2_an_untouched_guest_of_an_interrupted_local_setup_is_enabled() -> None:
    store = InMemoryAuthStore()
    store.put_user(guest_record(enabled=False, source_access=EMPTY))

    assert run_setup(store)

    assert_guest(store, enabled=True)
    assert ADMIN in store.users


def test_row_3_a_public_origin_rewrites_an_untouched_guest_before_creating_the_admin() -> None:
    store = InMemoryAuthStore()
    untouched = guest_record(enabled=False, source_access=EMPTY)
    store.put_user(untouched)

    assert run_setup(store, is_public=True)

    assert guest_of(store) == untouched
    assert store.users[GUEST].version.seq_no > 0
    assert written_order(store) == ["guest", "admin"]


def test_row_4_a_new_public_installation_creates_a_disabled_guest_after_the_admin() -> None:
    store = InMemoryAuthStore()

    assert run_setup(store, is_public=True)

    assert_guest(store, enabled=False)
    assert written_order(store) == ["admin", "guest"]


@pytest.mark.parametrize("is_public", [LOCAL, PUBLIC])
def test_row_5_an_existing_installation_gets_a_disabled_guest(is_public: bool) -> None:
    store = InMemoryAuthStore()
    put_admin(store)

    assert run_setup(store, is_public=is_public)

    assert_guest(store, enabled=False)


@pytest.mark.parametrize("is_public", [LOCAL, PUBLIC])
@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"enabled": True}, id="enabled"),
        pytest.param({"enabled": False, "source_access": EMPTY}, id="disabled-but-not-first"),
    ],
)
def test_row_6_another_built_in_guest_is_left_and_only_the_admin_is_created(
    is_public: bool, changes: dict[str, object]
) -> None:
    store = InMemoryAuthStore()
    # 先に別の書き込みがあるので、guest の `seq_no` は 0 でない。
    store.put_user(dataclasses.replace(guest_record(), username=Username("someone"), guest=None))
    existing = store.put_user(guest_record(**changes))

    assert run_setup(store, is_public=is_public)

    assert store.users[GUEST] == existing
    assert ADMIN in store.users


@pytest.mark.parametrize("is_public", [LOCAL, PUBLIC])
def test_row_7_a_restart_writes_nothing(is_public: bool) -> None:
    store = InMemoryAuthStore()
    assert run_setup(store, is_public=is_public)
    changed = dataclasses.replace(guest_of(store), source_access=AllSources(), enabled=True)
    store.put_user(changed)
    before = dict(store.users)
    store.calls.clear()

    assert run_setup(store, is_public=is_public)

    assert store.users == before
    assert {"create_user", "update_user"}.isdisjoint(store.calls)


def put_same_name_user(store: InMemoryAuthStore) -> None:
    record = new_user_record(
        GUEST,
        password_hash="hashed:their-password",
        role=Role.ADMIN,
        source_access=AllSources(),
        now=DEFAULT_NOW,
    )
    store.put_user(record)


def put_broken_guest(store: InMemoryAuthStore) -> None:
    store.put_user(guest_record())
    store.broken_users.add(GUEST)


@pytest.mark.parametrize("is_public", [LOCAL, PUBLIC])
@pytest.mark.parametrize("has_admin", [True, False])
@pytest.mark.parametrize("put_unusable", [put_same_name_user, put_broken_guest])
def test_row_8_an_unusable_guest_document_is_not_written_and_does_not_stop_the_setup(
    is_public: bool, has_admin: bool, put_unusable, caplog: pytest.LogCaptureFixture
) -> None:
    store = InMemoryAuthStore()
    put_unusable(store)
    existing = store.users[GUEST]
    if has_admin:
        put_admin(store)

    assert run_setup(store, is_public=is_public)

    assert store.users[GUEST] == existing
    assert ADMIN in store.users
    assert server_side_text(caplog.records).count(UNUSABLE_WARNING) >= 1
    assert [record.levelname for record in caplog.records if record.levelname == "WARNING"] == [
        "WARNING"
    ]


def test_the_warning_is_logged_once_across_retries(caplog: pytest.LogCaptureFixture) -> None:
    store = InMemoryAuthStore()
    put_same_name_user(store)
    store.failing.add("create_user")
    maintenance = make_maintenance(store)

    assert not maintenance.try_complete_setup()
    assert not maintenance.try_complete_setup()

    assert [record.levelname for record in caplog.records] == ["WARNING"]


def fail_the_nth_write(store: InMemoryAuthStore, n: int) -> None:
    """`n` 番目の利用者の書き込みを失敗させる(直前の書き込みの直後に止まった状態を作る)。"""
    num_writes = 0

    def guarded(write):
        def call(*args, **kwargs):
            nonlocal num_writes
            num_writes += 1
            if num_writes == n:
                raise StoreUnavailableError("auth store is unavailable")
            return write(*args, **kwargs)

        return call

    store.create_user = guarded(store.create_user)
    store.update_user = guarded(store.update_user)


# `nth` は、失敗させる書き込み(ローカル構成は 3 回、公開構成は 2 回書く)。
@pytest.mark.parametrize(
    ("is_public", "nth"), [(False, 1), (False, 2), (False, 3), (True, 1), (True, 2)]
)
def test_stopping_after_any_write_ends_with_the_same_result(is_public: bool, nth: int) -> None:
    store = InMemoryAuthStore()
    create_user, update_user = store.create_user, store.update_user
    fail_the_nth_write(store, nth)

    assert not run_setup(store, is_public=is_public)

    # 再起動(新しい `IdentityMaintenance`)。
    store.create_user, store.update_user = create_user, update_user
    assert run_setup(store, is_public=is_public)
    assert_guest(store, enabled=not is_public)
    assert ADMIN in store.users


@pytest.mark.parametrize("recreate_is_public", [LOCAL, PUBLIC])
def test_recreating_the_admin_of_an_upgraded_installation_does_not_enable_the_guest(
    recreate_is_public: bool,
) -> None:
    store = InMemoryAuthStore()
    put_admin(store)
    assert run_setup(store)
    del store.users[ADMIN]

    assert run_setup(store, is_public=recreate_is_public)

    assert_guest(store, enabled=False)


def test_a_setup_interrupted_locally_and_finished_publicly_never_enables_the_guest() -> None:
    store = InMemoryAuthStore()
    # ローカル構成で guest を作った直後に停止する。
    update_user = store.update_user
    fail_the_nth_write(store, 2)
    create_user = store.create_user
    assert not run_setup(store)
    store.create_user, store.update_user = create_user, update_user

    assert run_setup(store, is_public=True)
    del store.users[ADMIN]
    assert run_setup(store)

    assert_guest(store, enabled=False)


@pytest.mark.parametrize(
    "has_default_password_admin",
    [pytest.param(False, id="no-admin"), pytest.param(True, id="default-password-admin")],
)
def test_nothing_of_the_guest_is_written_while_a_public_origin_refuses_the_admin(
    has_default_password_admin: bool,
) -> None:
    store = InMemoryAuthStore()
    if has_default_password_admin:
        record = new_user_record(
            ADMIN,
            password_hash="hashed:admin",
            role=Role.ADMIN,
            source_access=AllSources(),
            now=DEFAULT_NOW,
        )
        store.put_user(record)
    maintenance = IdentityMaintenance(
        store=store,
        hasher=FakePasswordHasher(),
        clock=FixedClock(),
        setup_state=SetupState(),
        initial_admin_password=None,
        is_public=True,
    )

    assert not maintenance.try_complete_setup()

    assert GUEST not in store.users
    assert {"create_user", "update_user"}.isdisjoint(store.calls)


@pytest.mark.parametrize("is_public", [LOCAL, PUBLIC])
@pytest.mark.parametrize("has_admin", [True, False])
def test_a_rejected_guest_write_leaves_anonymous_access_off_and_finishes_the_setup(
    is_public: bool, has_admin: bool, caplog: pytest.LogCaptureFixture
) -> None:
    store = InMemoryAuthStore()
    store.rejected_users.add(GUEST)
    if has_admin:
        put_admin(store)
    services = build_identity_services(
        store=store,
        clock=FixedClock(),
        initial_admin_password=STRONG,
        is_public=is_public,
        hasher=FakePasswordHasher(),
    )

    assert services.maintenance.try_complete_setup()

    assert GUEST not in store.users
    assert services.guest_access.fetch_principal() is None
    assert services.sessions.login("admin", STRONG).principal.role is Role.ADMIN
    assert [account.username for account in services.users.list_users()] == ["admin"]
    assert server_side_text(caplog.records).count(UNUSABLE_WARNING) >= 1


def test_a_rejected_enabling_update_keeps_the_guest_disabled() -> None:
    store = InMemoryAuthStore()
    create_user = store.create_user

    def create_then_reject_updates(record):
        version = create_user(record)
        store.rejected_users.add(GUEST)
        return version

    store.create_user = create_then_reject_updates

    assert run_setup(store)

    assert_guest(store, enabled=False)
    assert ADMIN in store.users


def test_the_admin_is_not_created_while_the_rewrite_of_the_guest_is_rejected() -> None:
    store = InMemoryAuthStore()
    store.put_user(guest_record(enabled=False, source_access=EMPTY))
    store.rejected_users.add(GUEST)

    assert not run_setup(store, is_public=True)
    assert ADMIN not in store.users

    store.rejected_users.clear()
    assert run_setup(store, is_public=True)
    assert ADMIN in store.users


@pytest.mark.parametrize("operation", ["create_user", "update_user"])
def test_a_communication_failure_is_retried_until_the_guest_is_set_up(operation: str) -> None:
    store = InMemoryAuthStore()
    store.failing.add(operation)
    maintenance = make_maintenance(store)

    assert not maintenance.try_complete_setup()
    assert ADMIN not in store.users

    store.failing.clear()
    assert maintenance.try_complete_setup()
    assert_guest(store, enabled=True)


def test_a_conflicting_guest_write_is_retried() -> None:
    store = InMemoryAuthStore()
    update_user = store.update_user

    def conflict(*args, **kwargs):
        raise DocumentConflictError("document conflict")

    store.update_user = conflict
    maintenance = make_maintenance(store)

    assert not maintenance.try_complete_setup()

    store.update_user = update_user
    assert maintenance.try_complete_setup()
    assert_guest(store, enabled=True)
