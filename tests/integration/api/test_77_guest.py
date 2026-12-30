"""AIT-77: 組み込みの guest の制約と、資格情報の扱い(認証・認可設計書 v0.2 3・5.3・5.4・7、
v0.3 5.4・6.5・13.1)。

目的:
    実 `api` と実 `web` の上で、(1) 資格情報の「なし」だけが guest になること、(2) guest が管理機能・
    アカウント管理・パスワードのログインを使えないこと、(3) 代理トークンが検索だけに使えて元と一緒に
    失効し、発行口に `web` から届かないことを確かめる。Nginx の URI の正規化を通る経路は、実機でしか確認できない。

扱うシナリオ: AIT-77
"""

import http.client
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

import httpx
import pytest

from auth_support import (
    AUTH_API_PREFIX,
    GUEST_MARK_HEADER,
    GUEST_USERNAME,
    HTTP_TIMEOUT_SECONDS,
    PUBLIC_SESSION_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    SESSIONS_INDEX,
    TEMPORARY_PASSWORD,
    USERS_INDEX,
    WEB_URL,
    AdminSignIn,
    AuthIndices,
    UserAdmin,
    bearer_headers,
    cookie_headers,
    credential_id_of,
    fetch,
    fetch_me,
    login,
    session_token_of,
    web_get,
)
from support import (
    ADMIN_API_PREFIX,
    ADMIN_API_URL,
    SEARCH_API_PREFIX,
    expect_error,
    expect_json,
    format_instant,
    observed,
)

SOURCES_PATH = f"{SEARCH_API_PREFIX}/sources"
ME_PATH = f"{AUTH_API_PREFIX}/me"
TOKENS_PATH = f"{AUTH_API_PREFIX}/tokens"
ADMIN_SOURCES_PATH = f"{ADMIN_API_PREFIX}/sources"
CHAT_CREDENTIAL_PATH = "/internal/auth/v1/chat-credential"
DELEGATED_CREDENTIAL_PATH = "/internal/auth/v1/delegated-credential"
CHAT_AUTHORIZATION_HEADER = "X-Loreley-Chat-Authorization"
UNKNOWN_TOKEN = "A" * 43


def cookie(value: str, *, name: str = SESSION_COOKIE_NAME) -> dict[str, str]:
    return {"Cookie": f"{name}={value}"}


# ---- 「なし」と「不正」(5.3) ----


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Basic YWRtaW46YWRtaW4="},
        cookie(UNKNOWN_TOKEN, name=PUBLIC_SESSION_COOKIE_NAME),
    ],
    ids=["nothing", "basic", "cookie-of-the-other-configuration"],
)
def test_a_request_without_a_credential_is_served_as_the_guest(headers: dict[str, str]) -> None:
    search = fetch(SOURCES_PATH, headers)

    expect_json(search, 200)
    assert search.headers[GUEST_MARK_HEADER] == "1"
    assert expect_json(fetch_me(headers), 200) == {
        "username": GUEST_USERNAME,
        "role": "user",
        "password_change_required": False,
        "is_guest": True,
    }
    assert fetch(f"{AUTH_API_PREFIX}/verify?view=user", headers).status_code == 204
    assert fetch(f"{AUTH_API_PREFIX}/verify?view=admin", headers).status_code == 401


@pytest.mark.parametrize(
    "headers",
    [
        cookie(""),
        cookie("malformed"),
        cookie(UNKNOWN_TOKEN),
        # 値のない Bearer(末尾の空白は HTTP クライアントが送れない)。
        {"Authorization": "Bearer"},
        bearer_headers("malformed"),
        bearer_headers(UNKNOWN_TOKEN),
    ],
    ids=[
        "empty-cookie",
        "malformed-cookie",
        "unknown-cookie",
        "empty-bearer",
        "bad-bearer",
        "unknown-bearer",
    ],
)
def test_an_invalid_credential_does_not_fall_back_to_the_guest(headers: dict[str, str]) -> None:
    search = fetch(SOURCES_PATH, headers)

    expect_error(search, 401, "unauthenticated")
    assert GUEST_MARK_HEADER not in search.headers
    error = expect_error(fetch_me(headers), 401, "unauthenticated")
    assert error["details"] == {"guest_available": True}
    assert fetch(f"{AUTH_API_PREFIX}/verify?view=user", headers).status_code == 401


def test_an_expired_session_is_refused_instead_of_becoming_the_guest(
    user_admin: UserAdmin, auth_indices: AuthIndices
) -> None:
    user = user_admin.create_signed_in()
    past = format_instant(datetime.now(UTC) - timedelta(days=1))
    auth_indices.set_fields(SESSIONS_INDEX, credential_id_of(user.token), {"expires_at": past})

    expect_error(user.get(SOURCES_PATH), 401, "unauthenticated")


def test_a_logged_in_request_is_marked_as_not_the_guest(admin_sign_in: AdminSignIn) -> None:
    response = admin_sign_in.session.get(SOURCES_PATH)

    assert response.headers[GUEST_MARK_HEADER] == "0"


# ---- guest ができないこと(3・7 章) ----


def test_the_guest_cannot_use_the_admin_api_or_manage_an_account() -> None:
    origin = {"Origin": ADMIN_API_URL}
    requests = [
        ("GET", ADMIN_SOURCES_PATH, None),
        ("GET", f"{ADMIN_API_PREFIX}/users", None),
        ("POST", ADMIN_SOURCES_PATH, {}),
        (
            "PUT",
            f"{AUTH_API_PREFIX}/password",
            {"current_password": "x" * 12, "new_password": "y" * 12},
        ),
        ("GET", TOKENS_PATH, None),
        ("POST", TOKENS_PATH, {"name": "it", "expires_in_days": 1}),
        ("DELETE", f"{TOKENS_PATH}/{uuid.uuid4()}", None),
    ]

    for method, path, body in requests:
        response = httpx.request(
            method,
            f"{ADMIN_API_URL}{path}",
            json=body,
            headers=origin,
            timeout=HTTP_TIMEOUT_SECONDS,
        )

        expect_error(response, 401, "unauthenticated")


def test_the_guest_cannot_log_in_or_be_turned_into_another_user(
    admin_sign_in: AdminSignIn, user_admin: UserAdmin
) -> None:
    admin = admin_sign_in.session
    guest = user_admin.get(GUEST_USERNAME)

    # `!` は、保存されている照合できないハッシュの値。
    for password in ("!", TEMPORARY_PASSWORD):
        expect_error(login(GUEST_USERNAME, password), 401, "invalid_credentials")
    created = admin.post(
        f"{ADMIN_API_PREFIX}/users",
        {
            "username": GUEST_USERNAME,
            "password": TEMPORARY_PASSWORD,
            "role": "user",
            "source_access": guest["source_access"],
        },
    )
    expect_error(created, 400, "invalid_request")
    changes = {key: guest[key] for key in ("enabled", "source_access", "version")}
    promoted = httpx.put(
        f"{ADMIN_API_URL}{ADMIN_API_PREFIX}/users/{GUEST_USERNAME}",
        json=changes | {"role": "admin"},
        headers=admin.headers,
        timeout=HTTP_TIMEOUT_SECONDS,
    )
    expect_error(promoted, 400, "invalid_request")
    reset = httpx.put(
        f"{ADMIN_API_URL}{ADMIN_API_PREFIX}/users/{GUEST_USERNAME}/password",
        json={"password": TEMPORARY_PASSWORD},
        headers=admin.headers,
        timeout=HTTP_TIMEOUT_SECONDS,
    )
    expect_error(reset, 409, "cannot_modify_guest")
    assert user_admin.get(GUEST_USERNAME) == guest


@pytest.mark.parametrize("kind", ["session", "api_token"])
def test_a_credential_document_of_the_guest_cannot_be_used(
    auth_indices: AuthIndices, kind: str
) -> None:
    """何かの不具合で guest の資格情報の文書ができても、使えない(5.3)。"""
    guest = auth_indices.get(USERS_INDEX, GUEST_USERNAME)
    assert guest is not None
    token = secrets.token_urlsafe(32)
    if kind == "api_token":
        token = f"lrly_{token}"
    now = datetime.now(UTC)
    document = {
        "kind": kind,
        "username": GUEST_USERNAME,
        "auth_version": guest["auth_version"],
        "created_at": format_instant(now),
        "expires_at": format_instant(now + timedelta(hours=1)),
    }
    if kind == "api_token":
        document |= {"token_id": str(uuid.uuid4()), "name": "planted"}
    auth_indices.put(SESSIONS_INDEX, credential_id_of(token), document)
    try:
        headers = cookie_headers(token) if kind == "session" else bearer_headers(token)

        expect_error(fetch(SOURCES_PATH, headers), 401, "unauthenticated")
    finally:
        auth_indices.delete(SESSIONS_INDEX, credential_id_of(token))


# ---- 代理トークン(v0.3 5.4・6.5・13.1) ----


def issue_chat_credential(headers: dict[str, str] | None = None) -> httpx.Response:
    """AU-10。`web` の `auth_request` が呼ぶ EP。"""
    return fetch(CHAT_CREDENTIAL_PATH, headers)


def delegated_token_of(response: httpx.Response) -> str:
    assert response.status_code == 204, f"{response.status_code} {response.text[:300]}"
    scheme, _, token = response.headers[CHAT_AUTHORIZATION_HEADER].partition(" ")
    assert scheme == "Bearer" and len(token) == 43
    return token


def assert_no_token_is_issued(headers: dict[str, str]) -> None:
    response = issue_chat_credential(headers)

    assert response.status_code == 204, response.text[:300]
    assert CHAT_AUTHORIZATION_HEADER not in response.headers


def check_delegated_credential(token: str) -> httpx.Response:
    """AU-11。`chat` が呼ぶ EP。"""
    return fetch(DELEGATED_CREDENTIAL_PATH, bearer_headers(token))


def assert_delegated_token_is_search_only(token: str, *, guest_mark: str) -> None:
    assert check_delegated_credential(token).status_code == 204
    search = fetch(SOURCES_PATH, bearer_headers(token))
    expect_json(search, 200)
    assert search.headers[GUEST_MARK_HEADER] == guest_mark
    for path, headers in (
        (ADMIN_SOURCES_PATH, bearer_headers(token)),
        (ME_PATH, bearer_headers(token)),
        (TOKENS_PATH, bearer_headers(token)),
        (ADMIN_SOURCES_PATH, cookie_headers(token)),
        (ME_PATH, cookie_headers(token)),
        (SOURCES_PATH, cookie_headers(token)),
    ):
        expect_error(fetch(path, headers), 401, "unauthenticated")
    # 代理トークンを Cookie にしても、新しい代理トークンは作れない。
    assert_no_token_is_issued(cookie_headers(token))


def assert_delegated_token_is_refused(token: str) -> None:
    expect_error(check_delegated_credential(token), 401, "unauthenticated")
    expect_error(fetch(SOURCES_PATH, bearer_headers(token)), 401, "unauthenticated")


def test_the_delegated_token_of_the_guest_works_only_for_the_search_api(
    user_admin: UserAdmin,
) -> None:
    response = issue_chat_credential()
    token = delegated_token_of(response)

    assert response.headers["cache-control"] == "no-store"
    assert delegated_token_of(issue_chat_credential()) == token
    assert_delegated_token_is_search_only(token, guest_mark="1")

    with user_admin.configured_guest(enabled=False):
        assert_no_token_is_issued({})
        assert_delegated_token_is_refused(token)


def test_the_delegated_token_of_a_session_ends_with_the_session(user_admin: UserAdmin) -> None:
    admin = user_admin.create_signed_in(role="admin")
    token = delegated_token_of(issue_chat_credential(admin.headers))

    assert delegated_token_of(issue_chat_credential(admin.headers)) == token
    # 対照: 同じ利用者のセッションなら、管理機能を使える。
    expect_json(admin.get(ADMIN_SOURCES_PATH), 200)
    assert_delegated_token_is_search_only(token, guest_mark="0")

    assert admin.post(f"{AUTH_API_PREFIX}/logout").status_code == 204

    assert_delegated_token_is_refused(token)


def test_only_a_delegated_token_passes_the_delegated_credential_check(
    user_admin: UserAdmin,
) -> None:
    user = user_admin.create_signed_in()
    api_token = user.issue_api_token()

    for token in (user.token, api_token.token, UNKNOWN_TOKEN):
        expect_error(check_delegated_credential(token), 401, "unauthenticated")
    expect_error(fetch(DELEGATED_CREDENTIAL_PATH), 401, "unauthenticated")
    assert_no_token_is_issued(bearer_headers(api_token.token))


def test_a_user_who_must_change_the_password_gets_a_token_that_is_refused(
    user_admin: UserAdmin,
) -> None:
    username = user_admin.create()["username"]
    session = session_token_of(login(username, TEMPORARY_PASSWORD))

    token = delegated_token_of(issue_chat_credential(cookie_headers(session)))

    expect_error(check_delegated_credential(token), 403, "password_change_required")
    expect_error(fetch(SOURCES_PATH, bearer_headers(token)), 403, "password_change_required")


def raw_get(base_url: str, raw_path: str) -> tuple[int, http.client.HTTPMessage, str]:
    """パスを正規化せずに送る(HTTP クライアントは `..` を畳むため)。"""
    url = urlsplit(base_url)
    assert url.hostname is not None
    connection = http.client.HTTPConnection(url.hostname, url.port, timeout=HTTP_TIMEOUT_SECONDS)
    try:
        connection.request("GET", raw_path)
        response = connection.getresponse()
        return response.status, response.headers, response.read().decode(errors="replace")
    finally:
        connection.close()


@pytest.mark.parametrize(
    "raw_path",
    [
        # `web` がサブリクエストに使う location(`internal`)。
        "/internal/auth/chat",
        "/internal/auth/v1/chat-credential",
        "/internal/auth/v1/delegated-credential",
        "/api/../internal/auth/v1/chat-credential",
        "/api/%2e%2e/internal/auth/v1/chat-credential",
        "/api/%2E%2E%2Finternal/auth/v1/chat-credential",
        "/api/..%2finternal/auth/v1/chat-credential",
        "/api/chat/../../internal/auth/v1/chat-credential",
        "/api/chat/../../internal/auth/chat",
        "/api//../internal/auth/v1/chat-credential",
        "/internal%2fauth%2fv1%2fchat-credential",
        "//internal/auth/v1/chat-credential",
        "/internal/auth/v1/chat-credential#/../../../../api/",
        "/internal/auth/v1/chat-credential%3f/../../../../api/",
        "/internal/auth/v1/chat-credential/../../../../api/",
    ],
)
def test_the_web_server_does_not_relay_to_the_credential_endpoints(raw_path: str) -> None:
    # 対照: `web` は `api` に届き、`api` は発行できる状態(guest は有効)。
    expect_json(web_get(SOURCES_PATH), 200)

    status, headers, body = raw_get(WEB_URL, raw_path)

    observed(f"status of GET {raw_path} through web", status)
    assert status == 404, body[:300]
    assert CHAT_AUTHORIZATION_HEADER not in headers
