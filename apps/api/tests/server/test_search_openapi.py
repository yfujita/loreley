"""Admin API と Search API の共存(同じ `api` プロセス。SC 13.4)。

外側のアプリに両サブアプリをマウントして(偽物の Reader・`InlineRunner`。外部に接続しない)、
同時に応答すること、共通の挙動(エラー形式・`Cache-Control`・末尾スラッシュ)が同じこと、
OpenAPI が混ざらないこと、`operationId` が重ならないことを確かめる。区分の枠の分離は
`test_blocking_isolation.py`。
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from loreley_api.admin import ADMIN_API_PREFIX, create_admin_app
from loreley_api.health import create_health_router
from loreley_api.search import SEARCH_API_PREFIX, create_search_app
from loreley_api.server import SubAppMount, create_app
from tests.admin.factories import make_admin_dependencies
from tests.fakes.clock import FixedClock
from tests.fakes.in_memory_readers import InMemoryReaders
from tests.fakes.inline_runner import InlineRunner
from tests.fakes.principals import PrincipalLayer
from tests.openapi_structure import iter_operations, structure_problems
from tests.search.factories import make_search_dependencies

PREFIXES = [ADMIN_API_PREFIX, SEARCH_API_PREFIX]
# サブアプリの外(外側のアプリ)にある、公開しないパス。
OUTER_NEVER_PUBLISHED_PATHS = ["/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"]
SUB_APP_NEVER_PUBLISHED_PATHS = ["/docs", "/redoc", "/docs/oauth2-redirect"]


def make_client(
    *, admin_openapi_enabled: bool = False, search_openapi_enabled: bool = False
) -> TestClient:
    readers = InMemoryReaders()
    runner = InlineRunner()
    admin = make_admin_dependencies(readers, FixedClock(), runner)
    search = make_search_dependencies(readers, runner)
    app = create_app(
        routers=[create_health_router()],
        mounts=[
            SubAppMount(
                ADMIN_API_PREFIX,
                create_admin_app(admin, openapi_enabled=admin_openapi_enabled),
                guard=None,
            ),
            SubAppMount(
                SEARCH_API_PREFIX,
                create_search_app(search, openapi_enabled=search_openapi_enabled),
                guard=None,
            ),
        ],
    )
    return TestClient(PrincipalLayer(app))


def error_code_of(response: Any) -> str:
    assert response.headers["content-type"] == "application/json"
    return response.json()["error"]["code"]


def operation_ids_of(client: TestClient, prefix: str) -> set[str]:
    schema = client.get(f"{prefix}/openapi.json").json()
    return {operation["operationId"] for _, _, operation in iter_operations(schema)}


# --- 同時に応答する ---


def test_the_two_prefixes_are_different() -> None:
    assert ADMIN_API_PREFIX == "/api/admin/v1"
    assert SEARCH_API_PREFIX == "/api/search/v1"
    assert ADMIN_API_PREFIX != SEARCH_API_PREFIX


@pytest.mark.parametrize(
    "path",
    [
        "/healthz",
        f"{ADMIN_API_PREFIX}/meta",
        f"{ADMIN_API_PREFIX}/sources",
        f"{SEARCH_API_PREFIX}/documents",
        f"{SEARCH_API_PREFIX}/sources",
    ],
)
def test_a_representative_endpoint_of_each_api_responds_with_200(path: str) -> None:
    assert make_client().get(path).status_code == 200


def test_both_apis_respond_in_the_same_client_in_any_order() -> None:
    client = make_client()

    statuses = [
        client.get(f"{SEARCH_API_PREFIX}/sources").status_code,
        client.get(f"{ADMIN_API_PREFIX}/sources").status_code,
        client.get(f"{SEARCH_API_PREFIX}/documents").status_code,
        client.get("/healthz").status_code,
    ]

    assert statuses == [200, 200, 200, 200]


def test_a_path_of_one_api_is_a_404_under_the_other_prefix() -> None:
    client = make_client()

    assert client.get(f"{ADMIN_API_PREFIX}/documents").status_code == 404
    assert client.get(f"{SEARCH_API_PREFIX}/meta").status_code == 404


# --- 共通の挙動が両方で同じ ---


@pytest.mark.parametrize("prefix", PREFIXES)
def test_an_undefined_path_is_the_same_json_404_with_no_store(prefix: str) -> None:
    response = make_client().get(f"{prefix}/NO-SUCH-PATH")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/json"
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "error": {"code": "not_found", "message": "the path is not defined", "retryable": False}
    }


@pytest.mark.parametrize("prefix", PREFIXES)
def test_a_trailing_slash_is_a_json_404_and_not_a_redirect(prefix: str) -> None:
    response = make_client().get(f"{prefix}/sources/", follow_redirects=False)

    assert response.status_code == 404
    assert error_code_of(response) == "not_found"
    assert "location" not in response.headers


@pytest.mark.parametrize("prefix", PREFIXES)
def test_a_successful_response_has_no_store(prefix: str) -> None:
    assert make_client().get(f"{prefix}/sources").headers["cache-control"] == "no-store"


@pytest.mark.parametrize("prefix", PREFIXES)
def test_an_invalid_query_parameter_is_the_same_400_invalid_request(prefix: str) -> None:
    response = make_client().get(f"{prefix}/sources", params={"unknown": "1"})

    assert response.status_code == 400
    assert error_code_of(response) == "invalid_request"
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("prefix", PREFIXES)
def test_a_write_method_is_the_same_405(prefix: str) -> None:
    response = make_client().delete(f"{prefix}/sources")

    assert response.status_code == 405
    assert error_code_of(response) == "method_not_allowed"


# --- OpenAPI の分離 ---


@pytest.mark.parametrize("prefix", PREFIXES)
def test_the_openapi_is_not_published_by_default(prefix: str) -> None:
    response = make_client().get(f"{prefix}/openapi.json")

    assert response.status_code == 404
    assert error_code_of(response) == "not_found"


def test_each_openapi_is_published_separately_with_its_own_content() -> None:
    client = make_client(admin_openapi_enabled=True, search_openapi_enabled=True)

    admin = client.get(f"{ADMIN_API_PREFIX}/openapi.json")
    search = client.get(f"{SEARCH_API_PREFIX}/openapi.json")

    assert admin.status_code == search.status_code == 200
    assert admin.json() != search.json()
    assert admin.json()["info"]["title"] != search.json()["info"]["title"]
    assert admin.json()["servers"] == [{"url": ADMIN_API_PREFIX}]
    assert search.json()["servers"] == [{"url": SEARCH_API_PREFIX}]
    assert structure_problems(admin.json()) == []
    assert structure_problems(search.json()) == []


def test_the_openapi_of_one_api_does_not_contain_the_paths_of_the_other() -> None:
    client = make_client(admin_openapi_enabled=True, search_openapi_enabled=True)

    admin_paths = set(client.get(f"{ADMIN_API_PREFIX}/openapi.json").json()["paths"])
    search_paths = set(client.get(f"{SEARCH_API_PREFIX}/openapi.json").json()["paths"])

    assert search_paths == {"/documents", "/documents/{document_id}", "/sources"}
    assert "/documents" not in admin_paths
    assert "/meta" not in search_paths


@pytest.mark.parametrize(
    ("admin_enabled", "search_enabled"), [(True, False), (False, True)], ids=["admin", "search"]
)
def test_enabling_the_openapi_of_one_api_does_not_publish_the_other(
    admin_enabled: bool, search_enabled: bool
) -> None:
    client = make_client(admin_openapi_enabled=admin_enabled, search_openapi_enabled=search_enabled)

    admin = client.get(f"{ADMIN_API_PREFIX}/openapi.json")
    search = client.get(f"{SEARCH_API_PREFIX}/openapi.json")

    assert (admin.status_code == 200, search.status_code == 200) == (admin_enabled, search_enabled)


@pytest.mark.parametrize("openapi_enabled", [False, True])
def test_the_docs_and_the_outer_openapi_are_never_published(openapi_enabled: bool) -> None:
    client = make_client(
        admin_openapi_enabled=openapi_enabled, search_openapi_enabled=openapi_enabled
    )
    paths = OUTER_NEVER_PUBLISHED_PATHS + [
        f"{prefix}{path}" for prefix in PREFIXES for path in SUB_APP_NEVER_PUBLISHED_PATHS
    ]

    for path in paths:
        response = client.get(path)
        assert response.status_code == 404, path
        assert error_code_of(response) == "not_found", path


def test_the_operation_ids_of_the_two_apis_do_not_overlap() -> None:
    """型生成が、2 つの API の操作を混同しない(Admin の `list_sources` と Search の別名)。"""
    client = make_client(admin_openapi_enabled=True, search_openapi_enabled=True)

    admin_ids = operation_ids_of(client, ADMIN_API_PREFIX)
    search_ids = operation_ids_of(client, SEARCH_API_PREFIX)

    assert search_ids == {"search_documents", "fetch_document", "list_search_sources"}
    assert {"list_documents", "list_sources"} <= admin_ids
    assert admin_ids.isdisjoint(search_ids)
