"""AIT-89: 公開構成への切り替え(認証・認可設計書 v0.2 7 章の切り替えの表)。

目的:
    ローカル構成で有効な guest が、`LORELEY_PUBLIC_ORIGIN` を設定して `api` を作り直すと匿名利用できず、
    保存内容は変わらず、管理者が公開構成で有効にすると使えることを、実 `api`・実 `web` で確かめる。
    compose の変数が `api` に届くことと、切り替えをまたぐ保存内容は、単体テストでは確認できない。
    `web` は公開構成の値を読まないので、`https` の終端は置かず、`Origin` だけを公開構成の値にする。

扱うシナリオ: AIT-89
"""

from collections.abc import Iterator

import httpx
import pytest

from auth_support import (
    ADMIN_PASSWORD,
    ADMIN_USERNAME,
    ALL_SOURCES,
    AUTH_API_PREFIX,
    GUEST_USERNAME,
    HTTP_TIMEOUT_SECONDS,
    PUBLIC_SESSION_COOKIE_NAME,
    USERS_INDEX,
    AuthIndices,
    UserAdmin,
    Visitor,
    is_setup_incomplete,
    web_get,
)
from support import (
    ADMIN_API_PREFIX,
    ADMIN_API_URL,
    COMPONENT_RECOVERY_POLL_INTERVAL_SECONDS,
    COMPONENT_RECOVERY_TIMEOUT_SECONDS,
    SEARCH_API_PREFIX,
    ComposeControl,
    expect_error,
    expect_json,
    poll_until,
)

PUBLIC_ENV = {"LORELEY_PUBLIC_ORIGIN": "https://loreley-it.example.test"}
SOURCES_PATH = f"{SEARCH_API_PREFIX}/sources"
GUEST_PATH = f"{ADMIN_API_PREFIX}/users/{GUEST_USERNAME}"


@pytest.fixture(autouse=True)
def guest_in_the_initial_state(user_admin: UserAdmin) -> Iterator[None]:
    """ローカル構成で保存した「有効・全データソース」(公開の許可なし)で始め、終わりにも戻す。"""
    user_admin.update(GUEST_USERNAME, enabled=True, source_access=ALL_SOURCES)
    yield
    user_admin.update(GUEST_USERNAME, enabled=True, source_access=ALL_SOURCES)


def fetch_after_setup() -> httpx.Response:
    """作り直した `api` の初期セットアップを待って、匿名の一覧の応答を返す。"""
    return poll_until(
        lambda: Visitor().get(SOURCES_PATH),
        lambda response: not is_setup_incomplete(response),
        timeout_secs=COMPONENT_RECOVERY_TIMEOUT_SECONDS,
        poll_interval_secs=COMPONENT_RECOVERY_POLL_INTERVAL_SECONDS,
        what="the initial setup of api completing",
    )


def web_search_view_status() -> int:
    """`web` は作り直した `api` の新しいアドレスを引くまで 503 になる。"""
    return poll_until(
        lambda: web_get("/search/"),
        lambda response: response.status_code in (200, 302),
        timeout_secs=COMPONENT_RECOVERY_TIMEOUT_SECONDS,
        poll_interval_secs=COMPONENT_RECOVERY_POLL_INTERVAL_SECONDS,
        what="/search/ answering through web",
    ).status_code


def enable_guest_in_the_public_configuration() -> tuple[dict, dict]:
    """公開構成の管理者として、guest を有効にする。変更の前と後の利用者を返す。"""
    origin = {"Origin": PUBLIC_ENV["LORELEY_PUBLIC_ORIGIN"]}
    with httpx.Client(base_url=ADMIN_API_URL, timeout=HTTP_TIMEOUT_SECONDS) as client:
        login = client.post(
            f"{AUTH_API_PREFIX}/login",
            json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
            headers=origin,
        )
        expect_json(login, 200)
        token = login.cookies[PUBLIC_SESSION_COOKIE_NAME]
        headers = origin | {"Cookie": f"{PUBLIC_SESSION_COOKIE_NAME}={token}"}
        before = expect_json(client.get(GUEST_PATH, headers=headers), 200)
        body = {key: before[key] for key in ("role", "source_access", "version")}
        response = client.put(GUEST_PATH, json=body | {"enabled": True}, headers=headers)
        after = expect_json(response, 200)
        client.post(f"{AUTH_API_PREFIX}/logout", headers=headers)
    return before, after


def test_the_guest_needs_a_new_approval_in_the_public_configuration(
    auth_indices: AuthIndices, compose_control: ComposeControl
) -> None:
    saved_locally = auth_indices.get(USERS_INDEX, GUEST_USERNAME)

    with compose_control.recreated_api(PUBLIC_ENV):
        expect_error(fetch_after_setup(), 401, "unauthenticated")
        assert web_search_view_status() == 302
        assert auth_indices.get(USERS_INDEX, GUEST_USERNAME) == saved_locally

        before, after = enable_guest_in_the_public_configuration()

        assert (before["enabled"], before["needs_public_approval"]) == (False, True)
        assert (after["enabled"], after["needs_public_approval"]) == (True, False)
        expect_json(Visitor().get(SOURCES_PATH), 200)
        assert web_search_view_status() == 200
        approved = auth_indices.get(USERS_INDEX, GUEST_USERNAME)
        assert approved is not None and approved["guest_public_allowed"] is True

    # 公開構成で許可した内容は、ローカル構成を挟んで(保存せずに)戻しても有効のまま。
    expect_json(fetch_after_setup(), 200)
    assert auth_indices.get(USERS_INDEX, GUEST_USERNAME) == approved
    with compose_control.recreated_api(PUBLIC_ENV):
        expect_json(fetch_after_setup(), 200)


def test_saving_the_guest_in_the_local_configuration_withdraws_the_approval(
    user_admin: UserAdmin, auth_indices: AuthIndices, compose_control: ComposeControl
) -> None:
    with compose_control.recreated_api(PUBLIC_ENV):
        fetch_after_setup()
        enable_guest_in_the_public_configuration()
    fetch_after_setup()

    # 閲覧範囲だけの保存でも、公開の許可は取り消される。
    user_admin.update(GUEST_USERNAME, source_access=ALL_SOURCES)

    saved = auth_indices.get(USERS_INDEX, GUEST_USERNAME)
    assert saved is not None
    assert (saved["enabled"], saved["guest_public_allowed"]) == (True, False)
    with compose_control.recreated_api(PUBLIC_ENV):
        expect_error(fetch_after_setup(), 401, "unauthenticated")
