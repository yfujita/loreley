import dataclasses
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import timedelta
from itertools import islice

import pytest

from loreley_api.identity import (
    CredentialRevokedError,
    CurrentPasswordIncorrectError,
    InvalidCredentialsError,
    SessionIssueFailedError,
    StoreUnavailableError,
    TooManyAttemptsError,
)
from tests.identity.conftest import PASSWORD, World
from tests.log_records import server_side_text

NEW_PASSWORD = "a-new-long-password"


def change_password(world: World, authentication, current: str = PASSWORD):
    return world.services.sessions.change_password(
        authentication, current_password=current, new_password=NEW_PASSWORD
    )


def test_a_login_issues_a_session_for_12_hours(world: World) -> None:
    world.add_user("tanaka", password_change_required=True)

    session = world.services.sessions.login("tanaka", PASSWORD)

    assert session.principal.username == "tanaka"
    assert session.principal.password_change_required
    assert session.expires_at == world.clock.now() + timedelta(hours=12)
    assert session.token not in repr(session)
    assert world.authenticate(session.token) is not None


@pytest.mark.parametrize(
    ("username", "password"),
    [("tanaka", "wrong-password"), ("nobody", PASSWORD), ("disabled", PASSWORD), ("../x", "x")],
)
def test_every_login_failure_is_the_same_and_verifies_a_hash(
    world: World, username: str, password: str
) -> None:
    world.add_user("tanaka")
    world.add_user("disabled", enabled=False)

    with pytest.raises(InvalidCredentialsError):
        world.services.sessions.login(username, password)

    assert len(world.hasher.verified) == 1
    assert world.store.credentials == {}


def test_a_name_of_another_form_is_not_read_from_the_store(world: World) -> None:
    with pytest.raises(InvalidCredentialsError):
        world.services.sessions.login("Tanaka", PASSWORD)

    assert world.store.calls == []
    assert world.hasher.verified == [None]


def test_the_previous_session_is_deleted_when_logging_in(world: World) -> None:
    world.add_user("tanaka")
    first = world.services.sessions.login("tanaka", PASSWORD)

    second = world.services.sessions.login("tanaka", PASSWORD, previous_token=first.token)

    assert world.authenticate(first.token) is None
    assert world.authenticate(second.token) is not None


def test_a_logout_deletes_the_session_and_is_idempotent(world: World) -> None:
    world.add_user("tanaka")
    token = world.services.sessions.login("tanaka", PASSWORD).token

    for value in (token, token, None, "not-a-token"):
        world.services.sessions.logout(value)

    assert world.authenticate(token) is None


def test_a_logout_that_cannot_delete_fails(world: World) -> None:
    world.add_user("tanaka")
    token = world.services.sessions.login("tanaka", PASSWORD).token
    world.store.failing.add("delete_credential")

    with pytest.raises(StoreUnavailableError):
        world.services.sessions.logout(token)


def test_five_failures_block_the_name_even_with_the_right_password(world: World) -> None:
    world.add_user("tanaka")
    for _ in range(5):
        with pytest.raises(InvalidCredentialsError):
            world.services.sessions.login("tanaka", "wrong-password")

    with pytest.raises(TooManyAttemptsError) as error_info:
        world.services.sessions.login("tanaka", PASSWORD)

    assert error_info.value.retry_after_seconds == 60
    assert len(world.hasher.verified) == 5


def test_ten_logins_at_once_verify_at_most_five_passwords(world: World) -> None:
    world.add_user("tanaka")
    is_verification_released = threading.Event()
    verify = world.hasher.verify

    def verify_after_release(password_hash: str | None, password: str) -> bool:
        is_verification_released.wait(timeout=10)
        return verify(password_hash, password)

    world.hasher.verify = verify_after_release

    with ThreadPoolExecutor(max_workers=10) as executor:
        attempts = [
            executor.submit(world.services.sessions.login, "tanaka", "wrong-password")
            for _ in range(10)
        ]
        # 照合中の 5 件は結果が出ないので、先に終わるのは、照合せずに拒否された分。
        rejected = [attempt.exception() for attempt in islice(as_completed(attempts), 5)]
        is_verification_released.set()

    assert [type(error) for error in rejected] == [TooManyAttemptsError] * 5
    assert len(world.hasher.verified) == 5


def test_a_store_failure_during_login_does_not_count_as_a_failure(world: World) -> None:
    world.add_user("tanaka")
    world.store.failing.add("get_user")
    for _ in range(10):
        with pytest.raises(StoreUnavailableError):
            world.services.sessions.login("tanaka", PASSWORD)
    world.store.failing.clear()

    assert world.services.sessions.login("tanaka", PASSWORD)


def test_a_password_change_invalidates_every_other_credential(world: World) -> None:
    world.add_user("tanaka", password_change_required=True)
    authentication = world.login()
    other = world.services.sessions.login("tanaka", PASSWORD).token
    api_token = world.services.api_tokens.issue_token(
        authentication, name="cli", expires_in_days=30
    ).token

    session = change_password(world, authentication)

    assert not session.principal.password_change_required
    assert world.authenticate(session.token) is not None
    assert world.authenticate(other) is None
    assert world.authenticate(api_token) is None
    assert world.services.sessions.login("tanaka", NEW_PASSWORD)


def test_a_wrong_current_password_counts_as_a_failed_attempt(world: World) -> None:
    world.add_user("tanaka")
    authentication = world.login()
    for _ in range(5):
        with pytest.raises(CurrentPasswordIncorrectError):
            change_password(world, authentication, "wrong-password")

    with pytest.raises(TooManyAttemptsError):
        change_password(world, authentication)


@pytest.mark.parametrize(
    "changes", [{"enabled": False}, {"auth_version": "reset-by-admin"}], ids=["disabled", "reset"]
)
def test_an_admin_change_after_the_verification_is_not_overwritten(
    world: World, changes: dict
) -> None:
    record = world.add_user("tanaka")
    authentication = world.login()
    admin_record = dataclasses.replace(record, password_hash="set-by-admin", **changes)
    world.store.before_update.append(lambda: world.store.put_user(admin_record))

    with pytest.raises(CredentialRevokedError):
        change_password(world, authentication)

    assert world.user("tanaka") == admin_record


def test_a_role_change_during_the_password_change_is_kept(world: World) -> None:
    record = world.add_user("tanaka")
    authentication = world.login()
    renamed = dataclasses.replace(record, updated_at=record.updated_at + timedelta(seconds=1))
    edited = dataclasses.replace(renamed, role="admin")
    world.store.before_update.append(lambda: world.store.put_user(edited))

    change_password(world, authentication)

    assert world.user("tanaka").role == "admin"
    assert world.user("tanaka").password_hash == world.hasher.hash(NEW_PASSWORD)


def test_a_password_change_that_keeps_conflicting_gives_up_after_five_times(world: World) -> None:
    record = world.add_user("tanaka")
    authentication = world.login()
    world.store.before_update.extend([lambda: world.store.put_user(record)] * 5)

    with pytest.raises(StoreUnavailableError):
        change_password(world, authentication)

    assert world.store.calls.count("update_user") == 5


def test_the_session_of_a_login_keeps_the_version_of_the_verified_document(world: World) -> None:
    """照合の後に管理者の再設定が入ったら、発行するセッションは最初から無効になる。"""
    record = world.add_user("tanaka")
    create_credential = world.store.create_credential

    def reset_then_create(*args) -> None:
        world.store.put_user(dataclasses.replace(record, auth_version="reset-by-admin"))
        create_credential(*args)

    world.store.create_credential = reset_then_create

    session = world.services.sessions.login("tanaka", PASSWORD)

    assert world.authenticate(session.token) is None


def test_a_session_that_cannot_be_issued_after_the_change_is_told_apart(world: World) -> None:
    world.add_user("tanaka")
    authentication = world.login()
    world.store.failing.add("create_credential")

    with pytest.raises(SessionIssueFailedError):
        change_password(world, authentication)

    assert world.user("tanaka").password_hash == world.hasher.hash(NEW_PASSWORD)


def test_the_log_names_only_existing_users_and_no_secrets(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    world.add_user("tanaka")
    session = world.services.sessions.login("tanaka", PASSWORD)
    with pytest.raises(InvalidCredentialsError):
        world.services.sessions.login("mistyped-secret", PASSWORD)

    text = server_side_text(caplog.records)

    assert "login succeeded: username=tanaka" in text
    assert "mistyped-secret" not in text
    assert PASSWORD not in text
    assert session.token not in text
