"""`create_search_app`(サブアプリの組み立て。SD' 4.2。S 2.1・7)。"""

import dataclasses
from typing import Any

import pytest
from fastapi.testclient import TestClient

from loreley_api.common.http.errors import ApiError
from loreley_api.search import (
    SEARCH_API_PREFIX,
    SearchDependencies,
    create_search_app,
)
from loreley_api.server import SubAppMount, create_app
from tests.fakes.in_memory_readers import InMemoryReaders
from tests.fakes.inline_runner import InlineRunner
from tests.openapi_structure import structure_problems
from tests.search.factories import SEARCH_PREFIX, make_search_dependencies

OPENAPI_URL = f"{SEARCH_PREFIX}/openapi.json"
NEVER_PUBLISHED_PATHS = [
    "/docs",
    "/redoc",
    "/openapi.json",
    f"{SEARCH_PREFIX}/docs",
    f"{SEARCH_PREFIX}/redoc",
    f"{SEARCH_PREFIX}/docs/oauth2-redirect",
]
EXISTING_PATHS = [
    f"{SEARCH_PREFIX}/documents",
    f"{SEARCH_PREFIX}/documents/{'a' * 64}",
    f"{SEARCH_PREFIX}/sources",
]


def make_dependencies() -> SearchDependencies:
    return make_search_dependencies(InMemoryReaders(), InlineRunner())


def make_client(*, openapi_enabled: bool) -> TestClient:
    app = create_search_app(make_dependencies(), openapi_enabled=openapi_enabled)
    return TestClient(create_app(mounts=[SubAppMount(SEARCH_API_PREFIX, app, guard=None)]))


def error_code_of(response: Any) -> str:
    assert response.headers["content-type"] == "application/json"
    return response.json()["error"]["code"]


def test_the_prefix_is_the_documented_one() -> None:
    assert SEARCH_API_PREFIX == "/api/search/v1"


def test_the_search_app_has_no_documentation_openapi_or_redirects() -> None:
    app = create_search_app(make_dependencies())

    assert app.docs_url is None
    assert app.redoc_url is None
    assert app.openapi_url is None
    assert app.router.redirect_slashes is False


def test_the_search_app_alone_has_no_openapi_route() -> None:
    """素の `FastAPI(...)` のサブアプリは `/openapi.json` を公開するので、明示で止めている。"""
    client = TestClient(create_search_app(make_dependencies()))

    for path in ("/openapi.json", "/docs", "/redoc"):
        assert client.get(path).status_code == 404


def test_the_search_app_does_not_install_the_common_http_handlers_itself() -> None:
    """共通のハンドラは、外側の `create_app` がマウント時に設置する(二重にしない)。"""
    app = create_search_app(make_dependencies())

    assert ApiError not in app.exception_handlers
    assert app.user_middleware == []


def test_the_servers_and_the_info_are_fixed() -> None:
    schema = create_search_app(make_dependencies()).openapi()

    assert schema["servers"] == [{"url": "/api/search/v1"}]
    assert schema["info"] == {"title": "Loreley Search API", "version": "v1"}


@pytest.mark.parametrize("path", [f"{SEARCH_PREFIX}/unknown", f"{SEARCH_PREFIX}/documents/x/y"])
def test_an_undefined_path_is_a_json_404_with_no_store(path: str) -> None:
    response = make_client(openapi_enabled=False).get(path)

    assert response.status_code == 404
    assert response.headers["cache-control"] == "no-store"
    assert error_code_of(response) == "not_found"


@pytest.mark.parametrize("path", EXISTING_PATHS)
def test_a_trailing_slash_is_a_json_404_and_not_a_redirect(path: str) -> None:
    response = make_client(openapi_enabled=False).get(f"{path}/", follow_redirects=False)

    assert response.status_code == 404
    assert error_code_of(response) == "not_found"


@pytest.mark.parametrize("path", EXISTING_PATHS)
def test_only_get_is_defined(path: str) -> None:
    client = make_client(openapi_enabled=False)

    for method in (client.post, client.put, client.delete, client.patch):
        response = method(path)
        assert response.status_code == 405
        assert error_code_of(response) == "method_not_allowed"


def test_the_error_of_an_unknown_path_has_no_input_value() -> None:
    response = make_client(openapi_enabled=False).get(f"{SEARCH_PREFIX}/SENTINEL-PATH/extra")

    assert "SENTINEL" not in response.text


# --- OpenAPI の公開(`openapi_enabled`) ---


def test_the_openapi_json_is_a_json_404_by_default() -> None:
    response = make_client(openapi_enabled=False).get(OPENAPI_URL)

    assert response.status_code == 404
    assert error_code_of(response) == "not_found"


def test_the_openapi_is_disabled_when_the_argument_is_omitted() -> None:
    app = create_app(
        mounts=[SubAppMount(SEARCH_API_PREFIX, create_search_app(make_dependencies()), guard=None)]
    )

    assert TestClient(app).get(OPENAPI_URL).status_code == 404


def test_the_openapi_json_is_published_only_when_enabled() -> None:
    response = make_client(openapi_enabled=True).get(OPENAPI_URL)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    schema = response.json()
    assert structure_problems(schema) == []
    assert schema["servers"] == [{"url": "/api/search/v1"}]
    assert set(schema["paths"]) == {"/documents", "/documents/{document_id}", "/sources"}


def test_the_published_servers_do_not_follow_the_root_path_of_a_reverse_proxy() -> None:
    """FastAPI は公開時に `root_path` を `servers` へ足す。書き出し(足さない)と食い違うので固定。"""
    app = create_search_app(make_dependencies(), openapi_enabled=True)
    client = TestClient(
        create_app(mounts=[SubAppMount(SEARCH_API_PREFIX, app, guard=None)]), root_path="/proxy"
    )

    response = client.get(f"/proxy{OPENAPI_URL}")

    assert response.status_code == 200
    assert response.json()["servers"] == [{"url": "/api/search/v1"}]


def test_the_published_openapi_is_the_same_as_the_one_the_app_generates() -> None:
    app = create_search_app(make_dependencies(), openapi_enabled=True)
    client = TestClient(create_app(mounts=[SubAppMount(SEARCH_API_PREFIX, app, guard=None)]))

    assert client.get(OPENAPI_URL).json() == app.openapi()


@pytest.mark.parametrize("openapi_enabled", [False, True])
@pytest.mark.parametrize("path", NEVER_PUBLISHED_PATHS)
def test_the_interactive_documentation_is_never_published(openapi_enabled: bool, path: str) -> None:
    response = make_client(openapi_enabled=openapi_enabled).get(path)

    assert response.status_code == 404
    assert error_code_of(response) == "not_found"


def test_enabling_the_openapi_does_not_change_the_other_responses() -> None:
    for path in EXISTING_PATHS:
        disabled = make_client(openapi_enabled=False).get(path)
        enabled = make_client(openapi_enabled=True).get(path)

        assert (disabled.status_code, disabled.json()) == (enabled.status_code, enabled.json())


def test_the_dependencies_are_a_frozen_bundle() -> None:
    dependencies = make_dependencies()

    with pytest.raises(dataclasses.FrozenInstanceError):
        dependencies.source_list = None  # type: ignore[misc,assignment]
