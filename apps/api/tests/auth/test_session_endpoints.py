"""AU-01〜04(ログイン・ログアウト・me・パスワードの変更。認証・認可設計書 6 章)。"""

import json
import logging
from collections.abc import Callable
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from loreley_api.common.access import Role
from loreley_api.common.concurrency import (
    CATEGORY_PASSWORD_HASH,
    DEFAULT_CATEGORY_LIMITS,
    BlockingRunner,
)
from loreley_api.identity import CredentialKind
from tests.auth.conftest import PASSWORD, PUBLIC_ORIGIN, AuthWorld
from tests.log_records import server_side_text

LOGIN = "/api/auth/v1/login"
LOGOUT = "/api/auth/v1/logout"
ME = "/api/auth/v1/me"
PASSWORD_PATH = "/api/auth/v1/password"
NEW_PASSWORD = "brand-new-passphrase"


def error_of(response) -> dict:
    return response.json()["error"]


def violations_of(response) -> list[tuple[str, str]]:
    assert response.status_code == 400
    assert error_of(response)["code"] == "invalid_request"
    return [(item["field"], item["reason"]) for item in error_of(response)["details"]["errors"]]


def cookie_attributes(response) -> tuple[str, set[str]]:
    [header] = response.headers.get_list("set-cookie")
    pair, *attributes = header.split("; ")
    return pair, {attribute.lower() for attribute in attributes}


def log_in(client: TestClient, username: str = "tanaka", password: str = PASSWORD):
    return client.post(LOGIN, json={"username": username, "password": password})


def change_password(world: AuthWorld, client: TestClient, session: str, **body: object):
    values = {"current_password": PASSWORD, "new_password": NEW_PASSWORD, **body}
    return client.put(PASSWORD_PATH, json=values, headers=world.cookie(session))


@pytest.fixture
def tanaka(world: AuthWorld) -> AuthWorld:
    world.add_user("tanaka")
    return world


# --- ログインと Cookie ---


def test_logging_in_returns_me_and_a_cookie_that_authenticates(tanaka: AuthWorld) -> None:
    client = tanaka.client()

    response = log_in(client)

    assert response.status_code == 200
    assert response.json() == {
        "username": "tanaka",
        "role": "user",
        "password_change_required": False,
        "is_guest": False,
    }
    assert response.headers["cache-control"] == "no-store"
    pair, attributes = cookie_attributes(response)
    assert pair.startswith("loreley_session=")
    assert attributes == {"httponly", "samesite=lax", "path=/", "max-age=43200"}
    assert client.get(ME).json()["username"] == "tanaka"


def test_the_public_cookie_has_the_host_prefix_and_is_secure(
    make_world: Callable[..., AuthWorld],
) -> None:
    world = make_world(public_origin=PUBLIC_ORIGIN)
    world.add_user("tanaka")
    client = world.client()

    logged_in = log_in(client)
    logged_out = client.post(LOGOUT)

    pair, attributes = cookie_attributes(logged_in)
    assert pair.startswith("__Host-loreley_session=")
    assert attributes == {"httponly", "samesite=lax", "path=/", "max-age=43200", "secure"}
    cleared_pair, cleared_attributes = cookie_attributes(logged_out)
    assert cleared_pair == '__Host-loreley_session=""'
    # 削除は、`Max-Age` だけが違う。
    assert cleared_attributes == {"httponly", "samesite=lax", "path=/", "max-age=0", "secure"}


def test_logging_in_again_deletes_the_session_of_the_request(tanaka: AuthWorld) -> None:
    client = tanaka.client()
    old_session = tanaka.session_of("tanaka")

    response = client.post(
        LOGIN,
        json={"username": "tanaka", "password": PASSWORD},
        headers=tanaka.cookie(old_session),
    )

    assert response.status_code == 200
    assert len(tanaka.store.credentials) == 1
    assert tanaka.client().get(ME, headers=tanaka.cookie(old_session)).status_code == 401


@pytest.mark.parametrize(
    ("username", "password"),
    [
        ("tanaka", "wrong-password-value"),
        ("nobody", PASSWORD),
        ("Tanaka", PASSWORD),
        ("../admin", PASSWORD),
        ("", PASSWORD),
    ],
)
def test_every_kind_of_failed_login_is_the_same_401(
    tanaka: AuthWorld, username: str, password: str
) -> None:
    response = log_in(tanaka.client(), username, password)

    assert response.status_code == 401
    assert error_of(response)["code"] == "invalid_credentials"
    assert "set-cookie" not in response.headers


def test_the_sixth_attempt_is_429_with_retry_after_and_is_not_verified(
    tanaka: AuthWorld,
) -> None:
    client = tanaka.client()
    for _ in range(5):
        assert log_in(client, password="wrong-password-value").status_code == 401
    verified_count = len(tanaka.hasher.verified)

    response = log_in(client)

    assert response.status_code == 429
    assert error_of(response)["code"] == "too_many_attempts"
    assert error_of(response)["retryable"] is True
    assert response.headers["retry-after"] == "60"
    assert len(tanaka.hasher.verified) == verified_count


def test_a_login_without_an_origin_is_refused(tanaka: AuthWorld) -> None:
    client = tanaka.client()
    del client.headers["Origin"]

    response = log_in(client)

    assert (response.status_code, error_of(response)["code"]) == (403, "origin_not_allowed")
    assert tanaka.store.calls == []


def test_logging_in_is_503_until_the_initial_setup_is_complete(
    make_world: Callable[..., AuthWorld],
) -> None:
    world = make_world(is_setup_complete=False)

    response = log_in(world.client())

    assert (response.status_code, error_of(response)["code"]) == (503, "setup_incomplete")


def test_a_store_failure_at_login_is_503_without_a_cookie(tanaka: AuthWorld) -> None:
    tanaka.store.failing.add("create_credential")

    response = log_in(tanaka.client())

    assert (response.status_code, error_of(response)["code"]) == (503, "unavailable")
    assert "set-cookie" not in response.headers


def test_logging_in_is_a_retryable_503_while_the_hash_queue_is_full(
    make_world: Callable[..., AuthWorld],
) -> None:
    # 枠も待ちも 0 にして、埋まっている状態にする。
    runner = BlockingRunner(
        {**DEFAULT_CATEGORY_LIMITS, CATEGORY_PASSWORD_HASH: 0},
        queue_limits={CATEGORY_PASSWORD_HASH: 0},
    )
    world = make_world(runner=runner)
    world.add_user("tanaka")

    response = log_in(world.client())

    assert response.status_code == 503
    assert response.json()["error"] == {
        "code": "unavailable",
        "message": "the server is busy",
        "retryable": True,
    }
    assert "set-cookie" not in response.headers


def test_passwords_appear_neither_in_the_responses_nor_in_the_logs(
    tanaka: AuthWorld, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    client = tanaka.client()

    failed = log_in(client, password="SENTINEL-WRONG-PASSWORD")
    rejected = client.post(LOGIN, json={"username": "tanaka", "password": "SENTINEL" * 20})

    assert "SENTINEL" not in failed.text + rejected.text
    assert "SENTINEL" not in server_side_text(caplog.records)


# --- 入力の違反 ---


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ({}, [("username", "required"), ("password", "required")]),
        ({"username": 1, "password": None}, [("username", "type"), ("password", "type")]),
        (
            {"username": "a" * 129, "password": "p" * 129},
            [("username", "range"), ("password", "range")],
        ),
        (
            {"username": "tanaka", "password": "x", "remember": True},
            [("remember", "unknown_field")],
        ),
        ({"username": "tanaka", "password": "\ud800"}, [("password", "format")]),
    ],
)
def test_the_login_body_violations(
    tanaka: AuthWorld, body: dict[str, object], expected: list[tuple[str, str]]
) -> None:
    response = tanaka.client().post(
        LOGIN, content=_ascii_json(body), headers={"Content-Type": "application/json"}
    )

    assert violations_of(response) == expected


def test_a_username_of_128_characters_is_verified_and_not_an_input_error(
    tanaka: AuthWorld,
) -> None:
    assert log_in(tanaka.client(), "a" * 128).status_code == 401


@pytest.mark.parametrize(
    ("content", "content_type"),
    [
        (b"{", "application/json"),
        (b"", "application/json"),
        (b'{"username": NaN}', "application/json"),
        (b'{"username": "a", "password": "b"}', "text/plain"),
        (b"username=a&password=b", "application/x-www-form-urlencoded"),
    ],
)
def test_an_unreadable_body_is_400_without_details(
    tanaka: AuthWorld, content: bytes, content_type: str
) -> None:
    response = tanaka.client().post(LOGIN, content=content, headers={"Content-Type": content_type})

    assert response.status_code == 400
    assert error_of(response)["code"] == "invalid_request"
    assert "details" not in error_of(response)


def test_a_body_that_is_not_an_object_is_a_type_violation(tanaka: AuthWorld) -> None:
    assert violations_of(tanaka.client().post(LOGIN, json=[1])) == [("body", "type")]


def test_an_unknown_query_is_rejected(tanaka: AuthWorld) -> None:
    response = tanaka.client().post(
        f"{LOGIN}?next=x", json={"username": "tanaka", "password": PASSWORD}
    )

    assert violations_of(response) == [("next", "unknown_field")]


# --- ログアウト ---


def test_logging_out_deletes_the_session_and_clears_the_cookie(tanaka: AuthWorld) -> None:
    client = tanaka.client()
    log_in(client)

    response = client.post(LOGOUT)

    assert response.status_code == 204
    assert cookie_attributes(response)[1] >= {"max-age=0"}
    assert tanaka.store.credentials == {}
    assert client.get(ME).status_code == 401


@pytest.mark.parametrize("headers", [{}, {"Cookie": "loreley_session=not-a-token"}])
def test_logging_out_without_a_session_is_204(tanaka: AuthWorld, headers: dict[str, str]) -> None:
    assert tanaka.client().post(LOGOUT, headers=headers).status_code == 204


def test_the_cookie_is_kept_when_the_session_cannot_be_deleted(tanaka: AuthWorld) -> None:
    session = tanaka.session_of("tanaka")
    tanaka.store.failing.add("delete_credential")

    response = tanaka.client().post(LOGOUT, headers=tanaka.cookie(session))

    assert (response.status_code, error_of(response)["code"]) == (503, "unavailable")
    assert "set-cookie" not in response.headers


# --- me ---


def test_me_is_available_while_the_password_must_be_changed(world: AuthWorld) -> None:
    world.add_user("admin", role=Role.ADMIN, password_change_required=True)
    cookie = world.cookie(world.session_of("admin"))

    response = world.client().get(ME, headers=cookie)

    assert response.json() == {
        "username": "admin",
        "role": "admin",
        "password_change_required": True,
        "is_guest": False,
    }


def test_me_does_not_accept_bearer_credentials(tanaka: AuthWorld) -> None:
    headers = {"Authorization": f"Bearer {tanaka.session_of('tanaka')}"}

    assert tanaka.client().get(ME, headers=headers).status_code == 401


# --- パスワードの変更 ---


def test_changing_the_password_issues_a_new_session_and_revokes_the_others(
    world: AuthWorld,
) -> None:
    world.add_user("tanaka", password_change_required=True)
    session, other = world.session_of("tanaka"), world.session_of("tanaka")
    client = world.client()

    response = change_password(world, client, session)

    assert response.status_code == 200
    assert response.json()["password_change_required"] is False
    assert cookie_attributes(response)[0].startswith("loreley_session=")
    assert client.get(ME).status_code == 200
    for revoked in (session, other):
        assert world.client().get(ME, headers=world.cookie(revoked)).status_code == 401


def test_a_wrong_current_password_is_400_not_401(tanaka: AuthWorld) -> None:
    session = tanaka.session_of("tanaka")

    response = change_password(
        tanaka, tanaka.client(), session, current_password="wrong-password-value"
    )

    assert response.status_code == 400
    assert error_of(response)["code"] == "current_password_incorrect"


def test_wrong_current_passwords_count_toward_the_login_limit(tanaka: AuthWorld) -> None:
    session = tanaka.session_of("tanaka")
    client = tanaka.client()
    for _ in range(5):
        change_password(tanaka, client, session, current_password="wrong-password-value")

    response = change_password(tanaka, client, session)

    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"


@pytest.mark.parametrize(
    ("new_password", "reason"),
    [
        ("short", "range"),
        ("p" * 129, "range"),
        ("long-enough\u0007passphrase", "format"),
        (PASSWORD, "unsupported"),
    ],
)
def test_the_new_password_violations(tanaka: AuthWorld, new_password: str, reason: str) -> None:
    session = tanaka.session_of("tanaka")

    response = change_password(tanaka, tanaka.client(), session, new_password=new_password)

    assert violations_of(response) == [("new_password", reason)]
    assert tanaka.user("tanaka").password_hash == tanaka.hasher.hash(PASSWORD)


def test_a_new_password_equal_to_the_username_is_unsupported(world: AuthWorld) -> None:
    world.add_user("a-long-username")
    session = world.session_of("a-long-username")

    response = change_password(world, world.client(), session, new_password="a-long-username")

    assert violations_of(response) == [("new_password", "unsupported")]


def test_a_current_password_of_129_characters_is_400_without_being_verified(
    tanaka: AuthWorld,
) -> None:
    session = tanaka.session_of("tanaka")

    response = change_password(tanaka, tanaka.client(), session, current_password="p" * 129)

    assert violations_of(response) == [("current_password", "range")]
    assert tanaka.hasher.verified == []


@pytest.mark.parametrize(
    "changes", [{"enabled": False}, {"auth_version": "reset-by-admin"}], ids=["disabled", "reset"]
)
def test_an_admin_change_after_the_verification_is_401_and_is_kept(
    tanaka: AuthWorld, changes: dict[str, object]
) -> None:
    session = tanaka.session_of("tanaka")
    admin_record = replace(tanaka.user("tanaka"), **changes)
    tanaka.store.before_update.append(lambda: tanaka.store.put_user(admin_record))

    response = change_password(tanaka, tanaka.client(), session)

    assert (response.status_code, error_of(response)["code"]) == (401, "unauthenticated")
    assert "set-cookie" not in response.headers
    assert tanaka.user("tanaka") == admin_record


def test_the_password_endpoint_authenticates_before_it_reads_the_body(
    tanaka: AuthWorld,
) -> None:
    assert tanaka.client().put(PASSWORD_PATH, json={}).status_code == 401


def test_a_failure_to_issue_the_new_session_is_503_and_clears_the_cookie(
    tanaka: AuthWorld,
) -> None:
    session = tanaka.session_of("tanaka")
    tanaka.store.failing.add("create_credential")

    response = change_password(tanaka, tanaka.client(), session)

    assert (response.status_code, error_of(response)["code"]) == (503, "unavailable")
    assert cookie_attributes(response)[1] >= {"max-age=0"}
    assert tanaka.user("tanaka").password_hash == tanaka.hasher.hash(NEW_PASSWORD)


def test_a_failure_to_update_the_user_is_503_and_keeps_the_cookie(tanaka: AuthWorld) -> None:
    session = tanaka.session_of("tanaka")
    tanaka.store.failing.add("update_user")

    response = change_password(tanaka, tanaka.client(), session)

    assert response.status_code == 503
    assert "set-cookie" not in response.headers
    [record] = tanaka.store.credentials.values()
    assert record.kind is CredentialKind.SESSION


def _ascii_json(body: dict[str, object]) -> bytes:
    """対にならないサロゲートを `\\udXXX` のまま送る(httpx の `json=` は UTF-8 にできない)。"""
    return json.dumps(body).encode("ascii")
