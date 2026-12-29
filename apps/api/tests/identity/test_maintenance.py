import dataclasses
import time

import pytest

from loreley_api.common.access import AllSources, Role
from loreley_api.common.identifiers import Username
from loreley_api.identity import IdentityMaintenance, SetupState
from tests.fakes.clock import FixedClock
from tests.fakes.fake_password_hasher import FakePasswordHasher
from tests.fakes.in_memory_auth_store import InMemoryAuthStore
from tests.log_records import server_side_text

ADMIN = Username("admin")
STRONG = "a-strong-initial-password"


def make_maintenance(
    store: InMemoryAuthStore,
    *,
    password: str | None = None,
    is_public: bool = False,
    clock: FixedClock | None = None,
    **intervals: float,
) -> tuple[IdentityMaintenance, SetupState]:
    setup_state = SetupState()
    maintenance = IdentityMaintenance(
        store=store,
        hasher=FakePasswordHasher(),
        clock=clock or FixedClock(),
        setup_state=setup_state,
        initial_admin_password=password,
        is_public=is_public,
        **intervals,
    )
    return maintenance, setup_state


@pytest.mark.parametrize(
    ("password", "is_public", "expected"),
    [
        (None, False, "admin"),
        ("admin", False, "admin"),
        (STRONG, False, STRONG),
        (STRONG, True, STRONG),
    ],
)
def test_the_initial_admin_is_created(password: str | None, is_public: bool, expected: str) -> None:
    store = InMemoryAuthStore()
    maintenance, setup_state = make_maintenance(store, password=password, is_public=is_public)

    assert maintenance.try_complete_setup()

    record = store.users[ADMIN].record
    assert record.password_hash == FakePasswordHasher().hash(expected)
    assert (record.role, record.source_access) == (Role.ADMIN, AllSources())
    assert record.enabled and record.password_change_required
    assert setup_state.is_complete()


def test_an_existing_admin_is_never_overwritten() -> None:
    store = InMemoryAuthStore()
    make_maintenance(store)[0].try_complete_setup()
    changed = dataclasses.replace(
        store.users[ADMIN].record, password_hash="changed", role=Role.USER, enabled=False
    )
    store.put_user(changed)

    assert make_maintenance(store, password=STRONG)[0].try_complete_setup()

    assert store.users[ADMIN].record == changed


@pytest.mark.parametrize("password", [None, "admin"])
def test_a_public_origin_does_not_create_an_admin_with_a_known_password(
    password: str | None, caplog: pytest.LogCaptureFixture
) -> None:
    store = InMemoryAuthStore()
    maintenance, setup_state = make_maintenance(store, password=password, is_public=True)

    assert not maintenance.try_complete_setup()

    assert store.users == {}
    assert not setup_state.is_complete()
    assert "LORELEY_INITIAL_ADMIN_PASSWORD" in server_side_text(caplog.records)


@pytest.mark.parametrize("password", [None, STRONG])
def test_a_public_origin_rejects_an_admin_that_still_has_the_default_password(
    password: str | None,
) -> None:
    store = InMemoryAuthStore()
    make_maintenance(store)[0].try_complete_setup()
    maintenance, setup_state = make_maintenance(store, password=password, is_public=True)

    assert not maintenance.try_complete_setup()
    assert not setup_state.is_complete()


def test_a_changed_admin_passes_with_a_public_origin() -> None:
    store = InMemoryAuthStore()
    make_maintenance(store)[0].try_complete_setup()
    store.put_user(dataclasses.replace(store.users[ADMIN].record, password_change_required=False))

    assert make_maintenance(store, is_public=True)[0].try_complete_setup()


def test_an_admin_created_by_someone_else_in_the_meantime_is_accepted() -> None:
    store = InMemoryAuthStore()
    other = InMemoryAuthStore()
    make_maintenance(other)[0].try_complete_setup()
    get_user = store.get_user

    def read_nothing_then_another_creates(username: Username):
        result = get_user(username)
        store.put_user(other.users[ADMIN].record)
        return result

    store.get_user = read_nothing_then_another_creates

    assert make_maintenance(store)[0].try_complete_setup()


def test_nothing_is_written_until_the_indices_exist() -> None:
    store = InMemoryAuthStore()
    store.missing_indices = ("loreley-users",)
    maintenance, setup_state = make_maintenance(store)

    assert not maintenance.try_complete_setup()
    assert store.calls == ["find_missing_indices"]

    store.missing_indices = ()
    assert maintenance.try_complete_setup()
    assert setup_state.is_complete()


@pytest.mark.parametrize("operation", ["find_missing_indices", "get_user", "create_user"])
def test_a_store_failure_is_retried_later(operation: str) -> None:
    store = InMemoryAuthStore()
    store.failing.add(operation)
    maintenance, setup_state = make_maintenance(store)

    assert not maintenance.try_complete_setup()
    assert not setup_state.is_complete()

    store.failing.clear()
    assert maintenance.try_complete_setup()


def test_an_unexpected_error_does_not_end_the_setup(caplog: pytest.LogCaptureFixture) -> None:
    store = InMemoryAuthStore()

    def broken() -> None:
        raise RuntimeError("secret detail")

    store.find_missing_indices = broken

    assert not make_maintenance(store)[0].try_complete_setup()
    assert "error=RuntimeError" in server_side_text(caplog.records)


def wait_until(condition, timeout_seconds: float = 5.0) -> None:
    deadline = time.monotonic() + timeout_seconds
    while not condition():
        assert time.monotonic() < deadline, "condition was not met in time"
        time.sleep(0.005)


def test_the_thread_retries_the_setup_and_then_cleans_up() -> None:
    store = InMemoryAuthStore()
    store.failing.add("find_missing_indices")
    maintenance, setup_state = make_maintenance(
        store, retry_interval_seconds=0.01, cleanup_interval_seconds=0.01
    )

    maintenance.start()
    try:
        wait_until(lambda: store.calls.count("find_missing_indices") >= 2)
        assert not setup_state.is_complete()
        store.failing.clear()
        wait_until(setup_state.is_complete)
        store.failing.add("delete_expired_credentials")
        # 掃除が失敗しても、次の回を実行する。
        wait_until(lambda: store.calls.count("delete_expired_credentials") >= 2)
    finally:
        maintenance.stop()

    num_calls = len(store.calls)
    time.sleep(0.05)
    assert len(store.calls) == num_calls


def test_stopping_does_not_wait_for_the_retry_interval() -> None:
    store = InMemoryAuthStore()
    store.failing.add("*")
    maintenance, _ = make_maintenance(store, retry_interval_seconds=60)
    maintenance.start()
    wait_until(lambda: store.calls)

    started_at = time.monotonic()
    maintenance.stop()

    assert time.monotonic() - started_at < 1
