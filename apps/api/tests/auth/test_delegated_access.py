"""代理トークンの発行口(AU-10)・確認(AU-11)・使える先・失効の反映
(認証・認可設計書 v0.3 5.3・5.4・5.7・6.5)。
"""

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from loreley_api.auth import AUTH_API_PREFIX, INTERNAL_AUTH_API_PREFIX
from loreley_api.common.access import Role
from loreley_api.identity.tokens import credential_id_of
from tests.auth.conftest import ADMIN_PROBE, SEARCH_PROBE, AuthWorld
from tests.log_records import server_side_text

CHAT_CREDENTIAL = f"{INTERNAL_AUTH_API_PREFIX}/chat-credential"
DELEGATED_CREDENTIAL = f"{INTERNAL_AUTH_API_PREFIX}/delegated-credential"
CHAT_AUTHORIZATION = "x-loreley-chat-authorization"
ME = f"{AUTH_API_PREFIX}/me"
VERIFY_USER = f"{AUTH_API_PREFIX}/verify?view=user"
# 形は正しいが、登録されていないトークン。
UNKNOWN_TOKEN = "A" * 43

WorldFactory = Callable[..., AuthWorld]
Headers = Callable[[AuthWorld], dict[str, str]]


@pytest.fixture
def signed_in(world: AuthWorld) -> AuthWorld:
    world.add_guest()
    world.add_user("tanaka")
    world.add_user("admin", role=Role.ADMIN)
    return world


def get(world: AuthWorld, path: str, headers: dict[str, str] | None = None):
    # `Origin` も Cookie の保存もない、nginx のサブリクエストや `chat` と同じ呼び方。
    return TestClient(world.app).get(path, headers=headers or {})


def as_bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def session_cookie(world: AuthWorld, username: str = "tanaka") -> dict[str, str]:
    return world.cookie(world.session_of(username))


def chat_token(world: AuthWorld, headers: dict[str, str] | None = None) -> str:
    response = get(world, CHAT_CREDENTIAL, headers)
    assert response.status_code == 204
    scheme, token = response.headers[CHAT_AUTHORIZATION].split(" ")
    assert (scheme, len(token)) == ("Bearer", 43)
    return token


def statuses_of(world: AuthWorld, token: str) -> tuple[int, int]:
    """(AU-11, Search API)"""
    return (
        get(world, DELEGATED_CREDENTIAL, as_bearer(token)).status_code,
        get(world, SEARCH_PROBE, as_bearer(token)).status_code,
    )


# --- AU-10 ---


def test_a_session_cookie_gets_a_credential_of_its_user(
    signed_in: AuthWorld, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("DEBUG")
    cookie = session_cookie(signed_in)

    response = get(signed_in, CHAT_CREDENTIAL, cookie)

    assert (response.status_code, response.content) == (204, b"")
    assert response.headers["cache-control"] == "no-store"
    token = chat_token(signed_in, cookie)
    assert response.headers[CHAT_AUTHORIZATION] == f"Bearer {token}"
    assert token not in server_side_text(caplog.records)
    search = get(signed_in, SEARCH_PROBE, as_bearer(token))
    assert (search.json()["username"], search.headers["x-loreley-guest"]) == ("tanaka", "0")


def test_another_session_gets_another_credential(signed_in: AuthWorld) -> None:
    first = chat_token(signed_in, session_cookie(signed_in))

    second = chat_token(signed_in, session_cookie(signed_in))

    assert first != second


@pytest.mark.parametrize(
    "authorization",
    ["Basic dXNlcjpwYXNz", f"Bearer {UNKNOWN_TOKEN}", "Bearer broken"],
)
def test_the_cookie_counts_even_with_an_authorization(
    signed_in: AuthWorld, authorization: str
) -> None:
    headers = session_cookie(signed_in) | {"Authorization": authorization}

    token = chat_token(signed_in, headers)

    assert get(signed_in, SEARCH_PROBE, as_bearer(token)).json()["username"] == "tanaka"


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Basic dXNlcjpwYXNz"},
        {"Cookie": "theme=dark"},
        {"Cookie": f"__Host-loreley_session={UNKNOWN_TOKEN}"},
    ],
)
def test_no_credential_gets_the_credential_of_the_guest(
    signed_in: AuthWorld, headers: dict[str, str]
) -> None:
    token = chat_token(signed_in, headers)

    search = get(signed_in, SEARCH_PROBE, as_bearer(token))

    assert (search.json()["username"], search.headers["x-loreley-guest"]) == ("guest", "1")
    assert get(signed_in, DELEGATED_CREDENTIAL, as_bearer(token)).status_code == 204
    assert chat_token(signed_in) == token


def without_the_guest(world: AuthWorld) -> dict[str, str]:
    world.add_guest(enabled=False)
    return {}


NOT_ISSUED = [
    pytest.param(without_the_guest, id="guest-disabled"),
    pytest.param(lambda world: world.cookie(""), id="empty-cookie"),
    pytest.param(lambda world: world.cookie("broken"), id="malformed-cookie"),
    pytest.param(lambda world: world.cookie(UNKNOWN_TOKEN), id="unknown-cookie"),
    pytest.param(
        lambda world: world.cookie(world.api_token_of("tanaka")), id="api-token-in-cookie"
    ),
    pytest.param(
        lambda world: world.cookie(chat_token(world, session_cookie(world))),
        id="delegated-token-in-cookie",
    ),
    pytest.param(lambda world: as_bearer(world.session_of("tanaka")), id="session-bearer"),
    pytest.param(lambda world: as_bearer(world.api_token_of("tanaka")), id="api-token-bearer"),
    pytest.param(
        lambda world: as_bearer(chat_token(world, session_cookie(world))), id="delegated-bearer"
    ),
    pytest.param(lambda _: {"Authorization": "Bearer"}, id="empty-bearer"),
]


@pytest.mark.parametrize("headers", NOT_ISSUED)
def test_no_credential_is_issued_without_a_usable_session_or_guest(
    signed_in: AuthWorld, headers: Headers
) -> None:
    sent = headers(signed_in)

    response = get(signed_in, CHAT_CREDENTIAL, sent)

    # 401 は `chat` に返させる。
    assert (response.status_code, response.content) == (204, b"")
    assert CHAT_AUTHORIZATION not in response.headers


@pytest.mark.parametrize("failing", ["get_credential", "get_user"])
def test_a_store_failure_is_503_for_a_session(signed_in: AuthWorld, failing: str) -> None:
    cookie = session_cookie(signed_in)
    signed_in.store.failing.add(failing)

    response = get(signed_in, CHAT_CREDENTIAL, cookie)

    assert (response.status_code, response.json()["error"]["code"]) == (503, "unavailable")
    assert CHAT_AUTHORIZATION not in response.headers


def test_a_store_failure_is_503_for_the_guest(signed_in: AuthWorld) -> None:
    signed_in.store.failing.add("get_user")

    response = get(signed_in, CHAT_CREDENTIAL)

    assert (response.status_code, response.json()["error"]["code"]) == (503, "unavailable")
    assert CHAT_AUTHORIZATION not in response.headers


@pytest.mark.parametrize(
    "headers",
    [{}, {"Cookie": f"loreley_session={UNKNOWN_TOKEN}"}, as_bearer(UNKNOWN_TOKEN)],
    ids=["anonymous", "cookie", "bearer"],
)
@pytest.mark.parametrize("path", [CHAT_CREDENTIAL, DELEGATED_CREDENTIAL])
def test_the_internal_routes_are_503_before_the_setup(
    make_world: WorldFactory, path: str, headers: dict[str, str]
) -> None:
    world = make_world(is_setup_complete=False)
    world.add_guest()

    response = get(world, path, headers)

    assert (response.status_code, response.json()["error"]["code"]) == (503, "setup_incomplete")
    assert CHAT_AUTHORIZATION not in response.headers


@pytest.mark.parametrize(
    ("method", "path", "status"),
    [
        ("get", f"{CHAT_CREDENTIAL}?x=1", 400),
        ("get", f"{DELEGATED_CREDENTIAL}?x=1", 400),
        ("post", CHAT_CREDENTIAL, 405),
        ("post", DELEGATED_CREDENTIAL, 405),
        ("post", f"{INTERNAL_AUTH_API_PREFIX}/guest-credential", 404),
        ("get", f"{INTERNAL_AUTH_API_PREFIX}/openapi.json", 404),
    ],
)
def test_the_internal_app_has_nothing_else(
    signed_in: AuthWorld, method: str, path: str, status: int
) -> None:
    response = TestClient(signed_in.app).request(method, path)

    assert response.status_code == status
    assert CHAT_AUTHORIZATION not in response.headers


# --- AU-11 ---


def expired_delegated(world: AuthWorld) -> dict[str, str]:
    token = chat_token(world)
    world.clock.advance(seconds=3600)
    return as_bearer(token)


UNUSABLE = [
    pytest.param(lambda _: {}, id="nothing"),
    pytest.param(lambda _: {"Authorization": "Basic dXNlcjpwYXNz"}, id="basic"),
    pytest.param(lambda _: as_bearer("broken"), id="malformed"),
    pytest.param(lambda _: as_bearer(UNKNOWN_TOKEN), id="not-issued"),
    pytest.param(expired_delegated, id="expired"),
    pytest.param(lambda world: as_bearer(world.session_of("tanaka")), id="session-token"),
    pytest.param(lambda world: as_bearer(world.api_token_of("tanaka")), id="api-token"),
    pytest.param(lambda world: session_cookie(world), id="session-cookie"),
    pytest.param(lambda world: world.cookie(chat_token(world)), id="delegated-token-in-cookie"),
]


@pytest.mark.parametrize("headers", UNUSABLE)
def test_only_a_usable_delegated_bearer_passes_the_check(
    signed_in: AuthWorld, headers: Headers
) -> None:
    response = get(signed_in, DELEGATED_CREDENTIAL, headers(signed_in))

    assert (response.status_code, response.json()["error"]["code"]) == (401, "unauthenticated")


def test_a_passed_check_has_no_body(signed_in: AuthWorld) -> None:
    token = chat_token(signed_in, session_cookie(signed_in))

    response = get(signed_in, DELEGATED_CREDENTIAL, as_bearer(token))

    assert (response.status_code, response.content) == (204, b"")
    assert response.headers["cache-control"] == "no-store"


def test_a_user_who_must_change_the_password_gets_a_credential_that_is_refused(
    signed_in: AuthWorld,
) -> None:
    signed_in.add_user("tanaka", password_change_required=True)

    token = chat_token(signed_in, session_cookie(signed_in))

    for path in (DELEGATED_CREDENTIAL, SEARCH_PROBE):
        response = get(signed_in, path, as_bearer(token))
        assert (response.status_code, response.json()["error"]["code"]) == (
            403,
            "password_change_required",
        )


def test_the_public_configuration_reads_only_the_host_prefixed_cookie(
    make_world: WorldFactory,
) -> None:
    world = make_world(public_origin="https://loreley.example.com")
    world.add_guest(public_allowed=True)
    world.add_user("tanaka")
    session = world.session_of("tanaka")

    def guest_mark_of(cookie_name: str) -> str:
        token = chat_token(world, {"Cookie": f"{cookie_name}={session}"})
        return get(world, SEARCH_PROBE, as_bearer(token)).headers["x-loreley-guest"]

    assert guest_mark_of("__Host-loreley_session") == "0"
    # もう一方の構成の名前の Cookie は、資格情報なしの扱い。
    assert guest_mark_of("loreley_session") == "1"


# --- 使える先(5.3・5.4) ---


@pytest.mark.parametrize("username", ["tanaka", "admin"])
def test_a_session_bearer_is_401_for_the_search_api(signed_in: AuthWorld, username: str) -> None:
    response = get(signed_in, SEARCH_PROBE, as_bearer(signed_in.session_of(username)))

    assert (response.status_code, response.json()["error"]["code"]) == (401, "unauthenticated")


@pytest.mark.parametrize("path", [ADMIN_PROBE, ME, VERIFY_USER, f"{AUTH_API_PREFIX}/tokens"])
@pytest.mark.parametrize("username", [None, "tanaka", "admin"])
def test_the_credential_is_only_for_the_search_api(
    signed_in: AuthWorld, path: str, username: str | None
) -> None:
    cookie = {} if username is None else session_cookie(signed_in, username)
    token = chat_token(signed_in, cookie)
    # guest の値が出て 401 になる、という理由で合格しないことを確かめる。
    searched = get(signed_in, SEARCH_PROBE, as_bearer(token))
    assert searched.headers["x-loreley-guest"] == ("1" if username is None else "0")

    as_header = get(signed_in, path, as_bearer(token))
    as_cookie = get(signed_in, path, signed_in.cookie(token))

    assert (as_header.status_code, as_cookie.status_code) == (401, 401)


@pytest.mark.parametrize("username", [None, "admin"])
def test_the_credential_in_the_cookie_is_401_for_the_search_api(
    signed_in: AuthWorld, username: str | None
) -> None:
    cookie = {} if username is None else session_cookie(signed_in, username)
    token = chat_token(signed_in, cookie)

    assert get(signed_in, SEARCH_PROBE, signed_in.cookie(token)).status_code == 401


def test_an_expired_credential_is_401_for_the_search_api_even_with_a_cookie(
    signed_in: AuthWorld,
) -> None:
    cookie = session_cookie(signed_in)
    token = chat_token(signed_in, cookie)
    session_id = credential_id_of(cookie["Cookie"].partition("=")[2])
    signed_in.store.credentials[session_id] = replace(
        signed_in.store.credentials[session_id],
        expires_at=signed_in.clock.now() + timedelta(hours=2),
    )
    signed_in.clock.advance(seconds=3600)

    response = get(signed_in, SEARCH_PROBE, cookie | as_bearer(token))

    assert response.status_code == 401


# --- 失効と反映(5.7) ---


def log_out(world: AuthWorld, session: str) -> None:
    world.identity.sessions.logout(session)


def expire_session(world: AuthWorld, session: str) -> None:
    session_id = credential_id_of(session)
    record = world.store.credentials[session_id]
    world.store.credentials[session_id] = replace(record, expires_at=world.clock.now())


def change_user(world: AuthWorld, username: str, **changes: object) -> None:
    """`add_user` は `auth_version` も新しくするので、1 項目の変更は今の文書を書き換える。"""
    world.store.put_user(replace(world.user(username), **changes))


def disable_user(world: AuthWorld, _: str) -> None:
    change_user(world, "tanaka", enabled=False)


def change_auth_version(world: AuthWorld, _: str) -> None:
    """パスワードの変更・再設定。"""
    change_user(world, "tanaka", auth_version="f" * 32)


@pytest.mark.parametrize("revoke", [log_out, expire_session, disable_user, change_auth_version])
def test_revoking_the_session_stops_the_credential_from_the_next_request(
    signed_in: AuthWorld, revoke: Callable[[AuthWorld, str], None]
) -> None:
    session = signed_in.session_of("tanaka")
    token = chat_token(signed_in, signed_in.cookie(session))
    assert statuses_of(signed_in, token) == (204, 200)

    revoke(signed_in, session)

    assert statuses_of(signed_in, token) == (401, 401)


def test_a_changed_role_applies_to_the_next_request(signed_in: AuthWorld) -> None:
    token = chat_token(signed_in, session_cookie(signed_in, "admin"))
    assert get(signed_in, SEARCH_PROBE, as_bearer(token)).json()["role"] == "admin"

    change_user(signed_in, "admin", role=Role.USER)

    assert get(signed_in, SEARCH_PROBE, as_bearer(token)).json()["role"] == "user"


@pytest.mark.parametrize(
    ("break_guest", "status"),
    [
        (lambda world: world.add_guest(enabled=False), 401),
        (lambda world: world.store.users.clear(), 401),
        (lambda world: world.store.failing.add("get_user"), 503),
    ],
    ids=["disabled", "missing", "unreadable"],
)
def test_no_usable_credential_without_a_usable_guest(
    signed_in: AuthWorld, break_guest: Callable[[AuthWorld], object], status: int
) -> None:
    token = chat_token(signed_in)
    # 一度使えた値でも、次の呼び出しから断ることを確かめる。
    assert statuses_of(signed_in, token) == (204, 200)

    break_guest(signed_in)

    assert statuses_of(signed_in, token) == (status, status)


@pytest.mark.parametrize("failing", ["get_credential", "get_user"])
def test_a_store_failure_is_503_for_a_credential_of_a_session(
    signed_in: AuthWorld, failing: str
) -> None:
    token = chat_token(signed_in, session_cookie(signed_in))

    signed_in.store.failing.add(failing)

    assert statuses_of(signed_in, token) == (503, 503)


def test_the_credential_of_a_session_does_not_fall_back_to_the_guest(
    signed_in: AuthWorld,
) -> None:
    session = signed_in.session_of("tanaka")
    token = chat_token(signed_in, signed_in.cookie(session))

    log_out(signed_in, session)

    response = get(signed_in, SEARCH_PROBE, as_bearer(token))
    assert response.status_code == 401
    assert "x-loreley-guest" not in response.headers
