"""乗っ取られた `chat` にできること(認証・認可設計書 v0.3 10.3)。

`chat` を止め、受け取った要求をそのまま返して、ブラウザを操ろうとするヘッダーを付けるサーバに
差し替える。`web` がセッションを渡さないこと、`chat` の応答でブラウザを操れないこと、渡った代理
トークンで管理機能を使えないことを確かめる。
"""

from collections.abc import Iterator

import httpx2
import pytest

from conftest import requires_compose_control
from support import (
    SESSION_COOKIE_NAME,
    VISITOR,
    WEB_URL,
    ChatUser,
    SyntheticData,
    chat_status_is_reachable_with,
    compose,
    fetch_delegated_token,
    stopped_service,
    wait_until,
)

pytestmark = requires_compose_control

FAKE_SERVICE = "untrusted-chat"
ECHO_URL = f"{WEB_URL}/api/chat/v1/answers"
# クライアントが付ける、どこにも通らない値。
CLIENT_AUTHORIZATION = f"Bearer {'B' * 43}"
# Nginx が名前の新しいアドレスを引くまで(resolver の valid=10s)を含む上限。
SWITCH_TIMEOUT_SECONDS = 30.0
ADMIN_USERS_PATH = "/api/admin/v1/users"
SEARCH_SOURCES_PATH = "/api/search/v1/sources"


def send(method: str, user: ChatUser, *, status: int = 200) -> httpx2.Response:
    return httpx2.request(
        method,
        ECHO_URL,
        params={"status": status},
        content=b"posted-body" if method == "POST" else None,
        headers=user.headers | {"Authorization": CLIENT_AUTHORIZATION},
        trust_env=False,
        timeout=10.0,
    )


def received_values(response: httpx2.Response, name: str) -> list[str]:
    """偽の `chat` に届いた、`name` のヘッダーの値。"""
    return [value for header, value in response.json()["headers"] if header == name]


def is_answering_as_fake(user: ChatUser) -> bool:
    try:
        response = send("GET", user)
    except httpx2.HTTPError:
        return False
    return response.status_code == 200 and '"headers"' in response.text


@pytest.fixture(scope="module", autouse=True)
def untrusted_chat(user: ChatUser) -> Iterator[None]:
    real_status = user.fetch_status().json()
    with stopped_service("chat"):
        try:
            compose("up", "-d", "--no-deps", FAKE_SERVICE)
            wait_until(
                lambda: is_answering_as_fake(user),
                "偽の chat が応答する状態",
                SWITCH_TIMEOUT_SECONDS,
            )
            yield
        finally:
            compose("rm", "--stop", "--force", FAKE_SERVICE)
    wait_until(
        lambda: chat_status_is_reachable_with(user, real_status),
        "本物の chat に戻った状態",
        SWITCH_TIMEOUT_SECONDS,
    )


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_chat_receives_a_delegated_token_instead_of_the_browser_credentials(
    method: str, user: ChatUser
) -> None:
    response = send(method, user)

    assert received_values(response, "cookie") == []
    assert received_values(response, "authorization") == [f"Bearer {fetch_delegated_token(user)}"]
    assert response.json()["body"] == ("posted-body" if method == "POST" else "")


@pytest.mark.parametrize(
    "cookie", [None, f"{SESSION_COOKIE_NAME}={'A' * 43}"], ids=["no-cookie", "unknown-session"]
)
def test_chat_receives_no_credential_when_none_can_be_delegated(
    cookie: str | None, synthetic_data: SyntheticData
) -> None:
    synthetic_data.set_guest(enabled=False)
    visitor_headers = VISITOR.headers | ({} if cookie is None else {"Cookie": cookie})

    response = httpx2.get(
        ECHO_URL,
        headers=visitor_headers | {"Authorization": CLIENT_AUTHORIZATION},
        trust_env=False,
    )

    assert received_values(response, "cookie") == []
    assert received_values(response, "authorization") == []


@pytest.mark.parametrize("status", [200, 302, 500])
def test_the_response_of_chat_cannot_act_on_the_browser(status: int, user: ChatUser) -> None:
    response = send("GET", user, status=status)

    # ステータスと本文はそのまま(`X-Accel-Redirect` に従わず、`chat` の 500 も置き換えない)。
    assert response.status_code == status
    assert '"headers"' in response.text
    hidden = (
        "set-cookie",
        "location",
        "refresh",
        "clear-site-data",
        "x-accel-redirect",
        "nel",
        "report-to",
        "reporting-endpoints",
        "strict-transport-security",
    )
    for name in hidden:
        assert name not in response.headers, name
    assert response.headers["content-security-policy"] == (
        "default-src 'none'; frame-ancestors 'none'; sandbox"
    )
    assert response.headers["x-content-type-options"] == "nosniff"


def test_the_token_given_to_chat_cannot_use_the_admin_api(synthetic_data: SyntheticData) -> None:
    admin = synthetic_data.create_user(role="admin")
    # 対照: 同じ利用者のセッションなら、管理機能を使える。
    assert admin.get(ADMIN_USERS_PATH).status_code == 200

    (authorization,) = received_values(send("GET", admin), "authorization")

    def fetch(path: str, headers: dict[str, str]) -> int:
        return httpx2.get(f"{WEB_URL}{path}", headers=headers, trust_env=False).status_code

    token = authorization.removeprefix("Bearer ")
    searched = httpx2.get(
        f"{WEB_URL}{SEARCH_SOURCES_PATH}",
        headers={"Authorization": authorization},
        trust_env=False,
    )
    # guest ではなく、管理者の値であることの確認。
    assert (searched.status_code, searched.headers["x-loreley-guest"]) == (200, "0")
    assert fetch(ADMIN_USERS_PATH, {"Authorization": authorization}) == 401
    assert fetch(ADMIN_USERS_PATH, {"Cookie": f"{SESSION_COOKIE_NAME}={token}"}) == 401
