"""組み立てたアプリの全ルートの、資格情報がない・使えないときの扱い(guard の付け忘れの検出)。

資格情報なしで使えるのは、guest が有効なときの Search API と `me` だけ(認証・認可設計書 v0.2 5.4。
`verify?view=user` は `tests/auth/test_guest_access.py`)。ルートは各サブアプリの OpenAPI から
列挙するので、ルートを足すと自動で対象になる。
"""

import re
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from loreley_api.auth import AUTH_API_PREFIX, INTERNAL_AUTH_API_PREFIX
from loreley_api.main import ADMIN_API_PREFIX, SEARCH_API_PREFIX
from tests.openapi_structure import iter_operations
from tests.signed_in_app import SignedInApp

# Auth API で、資格情報がなくても使える EP(ログインと、冪等なログアウト)。
ANONYMOUS_AUTH_ROUTES = {
    ("POST", f"{AUTH_API_PREFIX}/login"),
    ("POST", f"{AUTH_API_PREFIX}/logout"),
}
GUEST_AUTH_ROUTES = {("GET", f"{AUTH_API_PREFIX}/me")}


def _routes_of(app: FastAPI, prefix: str) -> Iterator[tuple[str, str]]:
    [sub_app] = [route.app for route in app.routes if getattr(route, "path", None) == prefix]
    for method, path, _operation in iter_operations(sub_app.openapi()):
        yield method.upper(), prefix + re.sub(r"\{[^}]+\}", "x", path)


# 列挙が空振りしていないことは、代表のルートがあることで確かめる。
def _admin_routes(app: FastAPI) -> list[tuple[str, str]]:
    routes = list(_routes_of(app, ADMIN_API_PREFIX))
    assert ("GET", f"{ADMIN_API_PREFIX}/users") in routes
    return routes


def _search_routes(app: FastAPI) -> list[tuple[str, str]]:
    routes = list(_routes_of(app, SEARCH_API_PREFIX))
    assert ("GET", f"{SEARCH_API_PREFIX}/documents") in routes
    return routes


def _guarded_routes(app: FastAPI) -> list[tuple[str, str]]:
    return _admin_routes(app) + _search_routes(app)


def _statuses(
    client: TestClient, routes: list[tuple[str, str]], headers: dict[str, str]
) -> dict[tuple[str, str], int]:
    return {
        (method, path): client.request(method, path, headers=headers).status_code
        for method, path in routes
    }


def test_every_admin_and_search_route_is_401_without_credentials_while_the_guest_is_disabled(
    signed_in_app: SignedInApp,
) -> None:
    app = signed_in_app.build()
    signed_in_app.put_guest(enabled=False)
    routes = _guarded_routes(app)
    client = signed_in_app.anonymous_client(app)

    statuses = _statuses(client, routes, headers={})

    assert {route: status for route, status in statuses.items() if status != 401} == {}


def test_every_admin_route_is_401_without_credentials_while_the_guest_is_enabled(
    signed_in_app: SignedInApp,
) -> None:
    app = signed_in_app.build()
    signed_in_app.put_guest(enabled=True)
    routes = _admin_routes(app)

    statuses = _statuses(signed_in_app.anonymous_client(app), routes, headers={})

    assert {route: status for route, status in statuses.items() if status != 401} == {}


def test_every_search_route_is_the_guest_while_the_guest_is_enabled(
    signed_in_app: SignedInApp, unresolvable_invalid_hosts: None
) -> None:
    app = signed_in_app.build()
    signed_in_app.put_guest(enabled=True)
    client = signed_in_app.anonymous_client(app)

    for method, path in _search_routes(app):
        response = client.request(method, path)

        # 保存先は接続できないホストなので、状態は問わない。guest として guard を通ったことを見る。
        assert response.status_code != 401, path
        assert response.headers.get("x-loreley-guest") == "1", path


@pytest.mark.parametrize("is_guest_enabled", [False, True])
def test_every_auth_route_but_login_and_logout_refuses_no_credentials(
    signed_in_app: SignedInApp, is_guest_enabled: bool
) -> None:
    app = signed_in_app.build()
    signed_in_app.put_guest(enabled=is_guest_enabled)
    routes = set(_routes_of(app, AUTH_API_PREFIX))
    # 列挙が空振りしておらず、除くパスが実在することの確認。
    assert routes >= ANONYMOUS_AUTH_ROUTES | GUEST_AUTH_ROUTES
    anonymous = ANONYMOUS_AUTH_ROUTES | (GUEST_AUTH_ROUTES if is_guest_enabled else set())
    guarded = sorted(routes - anonymous)

    statuses = _statuses(signed_in_app.anonymous_client(app), guarded, headers={})

    assert {route: status for route, status in statuses.items() if status != 401} == {}


def test_the_only_routes_without_a_guard_are_the_two_credential_ones(
    signed_in_app: SignedInApp,
) -> None:
    app = signed_in_app.build()

    assert sorted(_routes_of(app, INTERNAL_AUTH_API_PREFIX)) == [
        ("GET", f"{INTERNAL_AUTH_API_PREFIX}/chat-credential"),
        ("GET", f"{INTERNAL_AUTH_API_PREFIX}/delegated-credential"),
    ]


@pytest.mark.parametrize("carrier", ["bearer", "cookie"])
def test_every_admin_and_auth_route_refuses_the_delegated_credential_of_an_admin(
    signed_in_app: SignedInApp, carrier: str
) -> None:
    app = signed_in_app.build()
    signed_in_app.put_guest(enabled=True)
    issued = signed_in_app.client(app).get(f"{INTERNAL_AUTH_API_PREFIX}/chat-credential")
    authorization = issued.headers["x-loreley-chat-authorization"]
    token = authorization.removeprefix("Bearer ")
    headers = {
        "bearer": {"Authorization": authorization},
        "cookie": {"Cookie": f"loreley_session={token}"},
    }[carrier]
    routes = _admin_routes(app) + sorted(
        set(_routes_of(app, AUTH_API_PREFIX)) - ANONYMOUS_AUTH_ROUTES
    )

    statuses = _statuses(signed_in_app.anonymous_client(app), routes, headers)

    assert {route: status for route, status in statuses.items() if status != 401} == {}
    # 発行できていない値で調べていないことの確認。
    check = signed_in_app.anonymous_client(app).get(
        f"{INTERNAL_AUTH_API_PREFIX}/delegated-credential",
        headers={"Authorization": authorization},
    )
    assert check.status_code == 204
    # guest ではなく、管理者の値であることの確認。
    searched = signed_in_app.anonymous_client(app).get(
        f"{SEARCH_API_PREFIX}/sources", headers={"Authorization": authorization}
    )
    assert searched.headers["x-loreley-guest"] == "0"


@pytest.mark.parametrize("credential", ["session", "api_token"])
def test_every_admin_route_refuses_bearer_credentials_of_an_admin(
    signed_in_app: SignedInApp, credential: str
) -> None:
    app = signed_in_app.build()
    routes = _admin_routes(app)
    token = signed_in_app.issue_token(credential)

    statuses = _statuses(
        signed_in_app.anonymous_client(app), routes, {"Authorization": f"Bearer {token}"}
    )

    assert {route: status for route, status in statuses.items() if status != 401} == {}


def test_every_admin_and_search_route_refuses_an_api_token_in_the_cookie(
    signed_in_app: SignedInApp,
) -> None:
    app = signed_in_app.build()
    routes = _guarded_routes(app)
    cookie = {"Cookie": f"loreley_session={signed_in_app.issue_token('api_token')}"}

    statuses = _statuses(signed_in_app.anonymous_client(app), routes, cookie)

    assert {route: status for route, status in statuses.items() if status != 401} == {}
