"""AIT-88: `web`(nginx)の認証(認証・認可設計書 10 章)。

目的:
    実 `web` → 実 `api` の `auth_request` で、View と Admin のアセットの配信可否、ログイン画面への遷移、
    `api` の停止時の扱いを確かめる。未ログインの扱いは、組み込みの guest の有効・無効で変わる。nginx の `auth_request`・`error_page`・`try_files` の組み合わせは、
    実機でしか確認できない。

扱うシナリオ: AIT-88
"""

import re
from collections.abc import Iterator

import httpx
import pytest

from auth_support import (
    ADMIN_PASSWORD,
    ADMIN_USERNAME,
    HTTP_TIMEOUT_SECONDS,
    TEMPORARY_PASSWORD,
    USER_PASSWORD,
    WEB_URL,
    AdminSignIn,
    UserAdmin,
    UserSession,
    cookie_headers,
    login,
    login_after_setup,
    session_token_of,
    web_get,
)
from support import (
    COMPONENT_RECOVERY_POLL_INTERVAL_SECONDS,
    COMPONENT_RECOVERY_TIMEOUT_SECONDS,
    ComposeControl,
    poll_until,
)

VIEW_PATHS = ("/search/", "/chat/", "/admin/")


@pytest.fixture(scope="module")
def user(user_admin: UserAdmin) -> UserSession:
    return user_admin.create_signed_in()


@pytest.fixture
def guest_disabled(user_admin: UserAdmin) -> Iterator[None]:
    with user_admin.configured_guest(enabled=False):
        yield


@pytest.fixture
def guest_enabled(user_admin: UserAdmin) -> Iterator[None]:
    with user_admin.configured_guest(enabled=True):
        yield


def script_path_of(page: httpx.Response, view: str) -> str:
    found = re.search(rf'"(/{view}/assets/[^"]+\.js)"', page.text)
    assert found is not None, f"no script in the {view} page: {page.status_code} {page.text[:300]}"
    return found[1]


def test_healthz_needs_no_login() -> None:
    response = web_get("/healthz")

    assert (response.status_code, response.text) == (200, "ok\n")


@pytest.mark.usefixtures("guest_disabled")
@pytest.mark.parametrize("path", VIEW_PATHS)
def test_a_view_sends_a_visitor_without_a_session_to_the_login_page(path: str) -> None:
    response = web_get(path)

    assert response.status_code == 302
    assert response.headers["location"] == f"/account/login?next={path}"
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.usefixtures("guest_disabled")
def test_next_keeps_the_original_query_string_as_is() -> None:
    path = "/search/?q=a%20b&source_ids=x&source_ids=y"

    response = web_get(path)

    assert response.headers["location"] == f"/account/login?next={path}"


@pytest.mark.usefixtures("guest_enabled")
def test_the_enabled_guest_opens_search_and_chat_but_not_admin() -> None:
    for view in ("search", "chat"):
        page = web_get(f"/{view}/")

        assert page.status_code == 200, view
        assert web_get(script_path_of(page, view)).status_code == 200, view

    admin = web_get("/admin/")

    assert admin.status_code == 302
    assert admin.headers["location"] == "/account/login?next=/admin/"


@pytest.mark.parametrize(
    ("path", "location"),
    [
        ("/", "/search/"),
        ("/search", "/search/"),
        ("/chat", "/chat/"),
        ("/admin", "/admin/"),
        ("/account", "/account/"),
    ],
)
def test_the_redirect_only_locations_need_no_login(path: str, location: str) -> None:
    response = web_get(path)

    assert response.status_code in (301, 302)
    assert response.headers["location"] == location


def test_the_account_page_and_the_search_and_chat_assets_need_no_login(user: UserSession) -> None:
    account = web_get("/account/")
    assert account.status_code == 200
    assert web_get(script_path_of(account, "account")).status_code == 200

    for view in ("search", "chat"):
        script = script_path_of(web_get(f"/{view}/", user.token), view)

        assert web_get(script).status_code == 200


@pytest.mark.usefixtures("guest_enabled")
def test_admin_assets_are_served_only_to_an_admin(
    admin_sign_in: AdminSignIn, user: UserSession
) -> None:
    admin_token = admin_sign_in.session.token
    script = script_path_of(web_get("/admin/", admin_token), "admin")

    served = web_get(script, admin_token)
    refused_to_visitor = web_get(script)
    refused_to_user = web_get(script, user.token)

    assert served.status_code == 200
    assert served.headers["cache-control"] == "private, max-age=31536000, immutable"
    # 302 にすると、HTML が JS として読まれる。
    assert refused_to_visitor.status_code == 401
    assert refused_to_user.status_code == 403


def test_a_user_opens_search_and_chat_but_gets_a_403_page_for_admin(user: UserSession) -> None:
    assert web_get("/search/", user.token).status_code == 200
    assert web_get("/chat/", user.token).status_code == 200

    refused = web_get("/admin/", user.token)

    assert refused.status_code == 403
    assert "/admin/assets/" not in refused.text
    assert 'href="/search/"' in refused.text


def test_every_view_forbids_framing(admin_sign_in: AdminSignIn) -> None:
    for path in ("/account/", *VIEW_PATHS):
        response = web_get(path, admin_sign_in.session.token)

        assert response.status_code == 200, path
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"], path


def test_the_error_pages_cannot_be_opened_directly() -> None:
    assert web_get("/errors/403.html").status_code == 404
    assert web_get("/errors/503.html").status_code == 404


def test_a_login_through_web_sets_a_local_session_cookie(user_admin: UserAdmin) -> None:
    """`web` が `Host`(ポートつき)をそのまま渡すので、Origin の検査が通る。"""
    username = user_admin.create()["username"]

    response = login(username, TEMPORARY_PASSWORD, base_url=WEB_URL)

    cookie = response.headers["set-cookie"].lower()
    assert session_token_of(response)
    for attribute in ("httponly", "samesite=lax", "path=/", "max-age=43200"):
        assert attribute in cookie
    assert "secure" not in cookie

    changed = httpx.put(
        f"{WEB_URL}/api/auth/v1/password",
        json={"current_password": TEMPORARY_PASSWORD, "new_password": USER_PASSWORD},
        headers=cookie_headers(session_token_of(response), base_url=WEB_URL),
        timeout=HTTP_TIMEOUT_SECONDS,
    )
    assert changed.status_code == 200, changed.text


def test_views_answer_503_without_any_app_content_while_api_is_down(
    admin_sign_in: AdminSignIn, compose_control: ComposeControl
) -> None:
    token = admin_sign_in.session.token
    admin_script = script_path_of(web_get("/admin/", token), "admin")

    with compose_control.stopped("api"):
        for path in VIEW_PATHS:
            response = web_get(path, token)

            assert response.status_code == 503, path
            assert "/assets/" not in response.text, path
        assert web_get(admin_script, token).status_code == 500
        assert web_get("/healthz").status_code == 200
        assert web_get("/account/").status_code == 200

    # 後のテストのために、`api` のセットアップと、`web` からの接続の回復を待つ。
    login_after_setup(ADMIN_USERNAME, ADMIN_PASSWORD)
    poll_until(
        lambda: web_get("/admin/", token),
        lambda response: response.status_code == 200,
        timeout_secs=COMPONENT_RECOVERY_TIMEOUT_SECONDS,
        poll_interval_secs=COMPONENT_RECOVERY_POLL_INTERVAL_SECONDS,
        what="/admin/ answering 200 again",
    )
