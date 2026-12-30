"""資格情報の「なし」と「不正」・経路ごとの guest の可否・代理資格情報の発行と検証
(認証・認可設計書 v0.2 5.3・5.4・13.1)。
"""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from loreley_api.auth import AUTH_API_PREFIX, INTERNAL_AUTH_API_PREFIX
from loreley_api.common.identifiers import Username
from tests.auth.conftest import ADMIN_PROBE, PUBLIC_ORIGIN, SEARCH_PROBE, AuthWorld
from tests.log_records import server_side_text

ME = f"{AUTH_API_PREFIX}/me"
VERIFY_USER = f"{AUTH_API_PREFIX}/verify?view=user"
VERIFY_ADMIN = f"{AUTH_API_PREFIX}/verify?view=admin"
CREDENTIAL = f"{INTERNAL_AUTH_API_PREFIX}/guest-credential"
MARK = "x-loreley-guest"
# 形は正しいが、登録されていないトークン。
UNKNOWN_TOKEN = "A" * 43

WorldFactory = Callable[..., AuthWorld]
Headers = Callable[[AuthWorld], dict[str, str]]


@pytest.fixture
def guest_world(world: AuthWorld) -> AuthWorld:
    world.add_guest()
    world.add_user("tanaka")
    return world


def get(world: AuthWorld, path: str, headers: dict[str, str] | None = None):
    return world.client().get(path, headers=headers or {})


def code_of(response) -> str:
    return response.json()["error"]["code"]


def expired_cookie(world: AuthWorld) -> dict[str, str]:
    cookie = world.cookie(world.session_of("tanaka"))
    world.clock.advance(seconds=3600)
    return cookie


def revoked_cookie(world: AuthWorld) -> dict[str, str]:
    cookie = world.cookie(world.session_of("tanaka"))
    world.add_user("tanaka", auth_version="f" * 32)
    return cookie


def cookie_of_value(value: str) -> Headers:
    return lambda world: world.cookie(value)


def bearer(value: str) -> Headers:
    return lambda _: {"Authorization": f"Bearer {value}".rstrip()}


ABSENT_CREDENTIALS = [
    pytest.param(lambda _: {}, id="nothing"),
    pytest.param(lambda _: {"Authorization": "Basic dXNlcjpwYXNz"}, id="basic"),
    pytest.param(
        lambda _: {"Cookie": f"__Host-loreley_session={UNKNOWN_TOKEN}"}, id="other-config"
    ),
    pytest.param(lambda _: {"Cookie": "theme=dark"}, id="unrelated-cookie"),
]

INVALID_COOKIES = [
    pytest.param(cookie_of_value(""), id="empty-cookie"),
    pytest.param(cookie_of_value("broken"), id="malformed-cookie"),
    pytest.param(cookie_of_value(UNKNOWN_TOKEN), id="unknown-cookie"),
    pytest.param(expired_cookie, id="expired-cookie"),
    pytest.param(revoked_cookie, id="revoked-cookie"),
    pytest.param(
        lambda world: world.cookie(world.api_token_of("tanaka")), id="api-token-in-cookie"
    ),
]

INVALID_BEARERS = [
    pytest.param(bearer(""), id="empty-bearer"),
    pytest.param(bearer("broken"), id="malformed-bearer"),
    pytest.param(bearer(UNKNOWN_TOKEN), id="unknown-bearer"),
    pytest.param(
        lambda world: {
            **world.cookie(world.session_of("tanaka")),
            "Authorization": f"Bearer {UNKNOWN_TOKEN}",
        },
        id="unknown-bearer-with-a-valid-cookie",
    ),
]

# Cookie しか受けない経路に、Cookie なしで Bearer(有効なものでも)。
BEARER_ONLY = [
    pytest.param(
        lambda world: {"Authorization": f"Bearer {world.session_of('tanaka')}"}, id="session-bearer"
    ),
    pytest.param(bearer(""), id="empty-bearer"),
    pytest.param(bearer("broken"), id="malformed-bearer"),
]


# --- 5.3 の表 ---


@pytest.mark.parametrize("headers", ABSENT_CREDENTIALS)
def test_no_credential_is_the_guest(guest_world: AuthWorld, headers: Headers) -> None:
    sent = headers(guest_world)

    search = get(guest_world, SEARCH_PROBE, sent)
    me = get(guest_world, ME, sent)

    assert (search.status_code, search.json()["username"]) == (200, "guest")
    assert me.json() == {
        "username": "guest",
        "role": "user",
        "password_change_required": False,
        "is_guest": True,
    }
    assert get(guest_world, VERIFY_USER, sent).status_code == 204


@pytest.mark.parametrize("headers", ABSENT_CREDENTIALS)
def test_no_credential_is_401_while_the_guest_is_disabled(
    world: AuthWorld, headers: Headers
) -> None:
    world.add_guest(enabled=False)
    sent = headers(world)

    statuses = [get(world, path, sent).status_code for path in (SEARCH_PROBE, ME, VERIFY_USER)]

    assert statuses == [401, 401, 401]
    assert get(world, ME, sent).json()["error"]["details"] == {"guest_available": False}


@pytest.mark.parametrize("headers", INVALID_COOKIES)
def test_an_invalid_cookie_is_401_and_never_the_guest(
    guest_world: AuthWorld, headers: Headers
) -> None:
    sent = headers(guest_world)

    search = get(guest_world, SEARCH_PROBE, sent)
    me = get(guest_world, ME, sent)

    assert (search.status_code, code_of(search)) == (401, "unauthenticated")
    assert MARK not in search.headers
    assert (me.status_code, me.json()["error"]["details"]) == (401, {"guest_available": True})
    assert get(guest_world, VERIFY_USER, sent).status_code == 401


@pytest.mark.parametrize("headers", INVALID_BEARERS)
def test_an_invalid_bearer_is_401_for_the_search_api(
    guest_world: AuthWorld, headers: Headers
) -> None:
    response = get(guest_world, SEARCH_PROBE, headers(guest_world))

    assert response.status_code == 401
    assert MARK not in response.headers


@pytest.mark.parametrize("headers", BEARER_ONLY)
def test_a_bearer_without_a_cookie_is_401_for_the_cookie_only_routes(
    guest_world: AuthWorld, headers: Headers
) -> None:
    sent = headers(guest_world)

    me = get(guest_world, ME, sent)

    assert (me.status_code, me.json()["error"]["details"]) == (401, {"guest_available": True})
    assert get(guest_world, VERIFY_USER, sent).status_code == 401


def test_the_cookie_of_the_public_configuration_is_the_one_that_counts(
    make_world: WorldFactory,
) -> None:
    world = make_world(public_origin=PUBLIC_ORIGIN)
    world.add_guest()

    other = get(world, SEARCH_PROBE, {"Cookie": f"loreley_session={UNKNOWN_TOKEN}"})
    current = get(world, SEARCH_PROBE, {"Cookie": "__Host-loreley_session="})

    assert (other.status_code, other.json()["username"]) == (200, "guest")
    assert current.status_code == 401


# --- 経路ごとの可否(5.4) ---


@pytest.mark.parametrize("path", [ADMIN_PROBE, VERIFY_ADMIN, f"{AUTH_API_PREFIX}/tokens"])
def test_the_guest_is_401_outside_the_routes_that_accept_it(
    guest_world: AuthWorld, path: str
) -> None:
    response = get(guest_world, path)

    assert (response.status_code, code_of(response)) == (401, "unauthenticated")


@pytest.mark.parametrize("suffix", ["verify", "verify?view=other", "verify?view=user&view=admin"])
def test_the_guest_is_401_for_a_verify_that_does_not_name_the_user_view(
    guest_world: AuthWorld, suffix: str
) -> None:
    assert get(guest_world, f"{AUTH_API_PREFIX}/{suffix}").status_code == 401


def test_an_unknown_query_of_the_guest_is_reported(guest_world: AuthWorld) -> None:
    assert get(guest_world, f"{ME}?x=1").status_code == 400


def test_a_logged_in_user_is_not_the_guest(guest_world: AuthWorld) -> None:
    cookie = guest_world.cookie(guest_world.session_of("tanaka"))
    guest_world.store.calls.clear()

    search = get(guest_world, SEARCH_PROBE, cookie)

    assert search.json()["username"] == "tanaka"
    assert search.headers[MARK] == "0"
    # guest の文書は読まない(利用者の読み取りは本人の 1 回だけ)。
    assert guest_world.store.calls == ["get_credential", "get_user"]
    assert get(guest_world, ME, cookie).json()["is_guest"] is False


def test_disabling_the_guest_applies_to_the_next_request(guest_world: AuthWorld) -> None:
    assert get(guest_world, SEARCH_PROBE).status_code == 200

    guest_world.add_guest(enabled=False)

    assert get(guest_world, SEARCH_PROBE).status_code == 401


@pytest.mark.parametrize("path", [SEARCH_PROBE, ME, VERIFY_USER])
def test_a_store_failure_is_503_for_an_anonymous_request(guest_world: AuthWorld, path: str) -> None:
    guest_world.store.failing.add("get_user")

    response = get(guest_world, path)

    assert (response.status_code, code_of(response)) == (503, "unavailable")
    assert MARK not in response.headers


@pytest.mark.parametrize("path", [SEARCH_PROBE, ME, VERIFY_USER])
def test_a_broken_guest_document_is_401(guest_world: AuthWorld, path: str) -> None:
    guest_world.store.broken_users.add(Username("guest"))

    assert get(guest_world, path).status_code == 401


def test_an_invalid_cookie_stays_401_when_the_guest_cannot_be_read(guest_world: AuthWorld) -> None:
    guest_world.store.failing.add("get_user")

    response = get(guest_world, ME, guest_world.cookie(""))

    assert response.status_code == 401
    assert response.json()["error"]["details"] == {"guest_available": False}


@pytest.mark.parametrize("path", [SEARCH_PROBE, ME, VERIFY_USER])
def test_the_setup_is_checked_before_the_guest(make_world: WorldFactory, path: str) -> None:
    world = make_world(is_setup_complete=False)
    world.add_guest()

    response = get(world, path)

    assert (response.status_code, code_of(response)) == (503, "setup_incomplete")
    assert world.store.calls == []


def test_an_anonymous_write_is_still_checked_for_the_origin(guest_world: AuthWorld) -> None:
    client = TestClient(guest_world.app, base_url=guest_world.origin)

    response = client.post(SEARCH_PROBE, headers={"Origin": "http://evil.example"})

    assert code_of(response) == "origin_not_allowed"
    assert MARK not in response.headers


# --- `X-Loreley-Guest` ---


@pytest.mark.parametrize(
    ("path", "status"),
    [(SEARCH_PROBE, 200), ("/api/search/v1/no-such-path", 404), ("/api/search/v1/broken", 500)],
)
def test_every_response_past_the_guard_is_marked(
    guest_world: AuthWorld, path: str, status: int
) -> None:
    cookie = guest_world.cookie(guest_world.session_of("tanaka"))

    anonymous = get(guest_world, path, {MARK: "0"})
    signed_in = get(guest_world, path, {**cookie, MARK: "1"})

    assert (anonymous.status_code, anonymous.headers[MARK]) == (status, "1")
    assert (signed_in.status_code, signed_in.headers[MARK]) == (status, "0")


@pytest.mark.parametrize("path", [ME, VERIFY_USER, ADMIN_PROBE])
def test_only_the_search_api_is_marked(guest_world: AuthWorld, path: str) -> None:
    cookie = guest_world.cookie(guest_world.session_of("tanaka"))

    assert MARK not in get(guest_world, path, cookie).headers


# --- 代理資格情報(AU-09 と Search API での検証) ---


def issue(world: AuthWorld):
    return TestClient(world.app).post(CREDENTIAL)


def as_bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_a_credential_is_issued_without_authentication(
    guest_world: AuthWorld, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("DEBUG")

    response = issue(guest_world)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert set(response.json()) == {"token", "expires_at"}
    token = response.json()["token"]
    assert issue(guest_world).json()["token"] == token
    assert token not in server_side_text(caplog.records)


def test_the_credential_is_the_guest_for_the_search_api(guest_world: AuthWorld) -> None:
    token = issue(guest_world).json()["token"]

    response = TestClient(guest_world.app).get(SEARCH_PROBE, headers=as_bearer(token))

    assert (response.status_code, response.json()["username"]) == (200, "guest")
    assert response.headers[MARK] == "1"


@pytest.mark.parametrize("path", [ADMIN_PROBE, ME, VERIFY_USER, f"{AUTH_API_PREFIX}/tokens"])
def test_the_credential_is_only_for_the_search_api(guest_world: AuthWorld, path: str) -> None:
    token = issue(guest_world).json()["token"]

    as_header = get(guest_world, path, as_bearer(token))
    as_cookie = get(guest_world, path, guest_world.cookie(token))

    assert (as_header.status_code, as_cookie.status_code) == (401, 401)


def test_the_credential_in_the_cookie_is_401_for_the_search_api(guest_world: AuthWorld) -> None:
    token = issue(guest_world).json()["token"]

    assert get(guest_world, SEARCH_PROBE, guest_world.cookie(token)).status_code == 401


def test_disabling_the_guest_stops_an_issued_credential(guest_world: AuthWorld) -> None:
    token = issue(guest_world).json()["token"]

    guest_world.add_guest(enabled=False)

    assert get(guest_world, SEARCH_PROBE, as_bearer(token)).status_code == 401


def test_an_expired_credential_is_401(guest_world: AuthWorld) -> None:
    token = issue(guest_world).json()["token"]

    guest_world.clock.advance(seconds=3600)

    assert get(guest_world, SEARCH_PROBE, as_bearer(token)).status_code == 401


@pytest.mark.parametrize(
    ("break_guest", "status"),
    [
        (lambda world: world.add_guest(enabled=False), 401),
        (lambda world: world.store.users.clear(), 401),
        (lambda world: world.store.broken_users.add(Username("guest")), 401),
        (lambda world: world.store.failing.add("get_user"), 503),
    ],
    ids=["disabled", "missing", "broken", "unreadable"],
)
def test_no_usable_credential_without_a_usable_guest(
    guest_world: AuthWorld, break_guest, status: int
) -> None:
    token = issue(guest_world).json()["token"]

    break_guest(guest_world)

    assert issue(guest_world).status_code == status
    assert get(guest_world, SEARCH_PROBE, as_bearer(token)).status_code == status


def test_no_credential_is_issued_before_the_setup(make_world: WorldFactory) -> None:
    world = make_world(is_setup_complete=False)
    world.add_guest()

    response = issue(world)

    assert (response.status_code, code_of(response)) == (503, "setup_incomplete")


@pytest.mark.parametrize(
    ("method", "path", "status"),
    [
        ("get", CREDENTIAL, 405),
        ("post", f"{CREDENTIAL}?x=1", 400),
        ("get", f"{INTERNAL_AUTH_API_PREFIX}/openapi.json", 404),
    ],
)
def test_the_internal_app_has_nothing_else(
    guest_world: AuthWorld, method: str, path: str, status: int
) -> None:
    assert TestClient(guest_world.app).request(method, path).status_code == status
