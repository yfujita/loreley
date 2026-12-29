"""組み立てたアプリの全ルートが、資格情報なしでは使えないこと(guard の付け忘れの検出)。

ルートは各サブアプリの OpenAPI から列挙するので、ルートを足すと自動で対象になる。
"""

import re
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from loreley_api.auth import AUTH_API_PREFIX
from loreley_api.main import ADMIN_API_PREFIX, SEARCH_API_PREFIX
from tests.openapi_structure import iter_operations
from tests.signed_in_app import SignedInApp

GUARDED_PREFIXES = (ADMIN_API_PREFIX, SEARCH_API_PREFIX)
# Auth API で、資格情報がなくても使える EP(ログインと、冪等なログアウト)。
ANONYMOUS_AUTH_ROUTES = {
    ("POST", f"{AUTH_API_PREFIX}/login"),
    ("POST", f"{AUTH_API_PREFIX}/logout"),
}


def _routes_of(app: FastAPI, prefix: str) -> Iterator[tuple[str, str]]:
    [sub_app] = [route.app for route in app.routes if getattr(route, "path", None) == prefix]
    for method, path, _operation in iter_operations(sub_app.openapi()):
        yield method.upper(), prefix + re.sub(r"\{[^}]+\}", "x", path)


def _guarded_routes(app: FastAPI) -> list[tuple[str, str]]:
    routes = [route for prefix in GUARDED_PREFIXES for route in _routes_of(app, prefix)]
    # 列挙が空振りしていないことの確認。
    assert ("GET", f"{ADMIN_API_PREFIX}/users") in routes
    assert ("GET", f"{SEARCH_API_PREFIX}/documents") in routes
    return routes


def _statuses(
    client: TestClient, routes: list[tuple[str, str]], headers: dict[str, str]
) -> dict[tuple[str, str], int]:
    return {
        (method, path): client.request(method, path, headers=headers).status_code
        for method, path in routes
    }


def test_every_admin_and_search_route_is_401_without_credentials(
    signed_in_app: SignedInApp,
) -> None:
    app = signed_in_app.build()
    routes = _guarded_routes(app)
    client = signed_in_app.anonymous_client(app)

    statuses = _statuses(client, routes, headers={})

    assert {route: status for route, status in statuses.items() if status != 401} == {}


def test_every_auth_route_but_login_and_logout_is_401_without_credentials(
    signed_in_app: SignedInApp,
) -> None:
    app = signed_in_app.build()
    routes = set(_routes_of(app, AUTH_API_PREFIX))
    # 列挙が空振りしておらず、除くパスが実在することの確認。
    assert ("GET", f"{AUTH_API_PREFIX}/me") in routes
    assert routes >= ANONYMOUS_AUTH_ROUTES
    guarded = sorted(routes - ANONYMOUS_AUTH_ROUTES)

    statuses = _statuses(signed_in_app.anonymous_client(app), guarded, headers={})

    assert {route: status for route, status in statuses.items() if status != 401} == {}


@pytest.mark.parametrize("credential", ["session", "api_token"])
def test_every_admin_route_refuses_bearer_credentials_of_an_admin(
    signed_in_app: SignedInApp, credential: str
) -> None:
    app = signed_in_app.build()
    routes = list(_routes_of(app, ADMIN_API_PREFIX))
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
