"""閲覧範囲による認可(認証・認可の設計書 12 章)を、SEP-01〜03 の HTTP 越しに確かめる。

guard の代わりに `PrincipalLayer` で `Principal` を置く。guard 自体は `auth` のテストが確かめる。
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from loreley_api.common.access import Principal
from loreley_api.common.results import Failed
from loreley_api.search import create_search_app
from loreley_api.server import SubAppMount, create_app
from tests.fakes.in_memory_readers import InMemoryReaders
from tests.fakes.inline_runner import InlineRunner
from tests.fakes.principals import ADMIN_PRINCIPAL, PrincipalLayer, selected_principal
from tests.search.factories import (
    DOCUMENT_ID,
    SEARCH_PREFIX,
    make_search_dependencies,
    scored_hit,
    script_search,
)

DOCUMENTS = f"{SEARCH_PREFIX}/documents"
DOCUMENT = f"{DOCUMENTS}/{DOCUMENT_ID}"
SOURCES = f"{SEARCH_PREFIX}/sources"


def client_of(
    readers: InMemoryReaders, inline_runner: InlineRunner, principal: Principal
) -> TestClient:
    deps = make_search_dependencies(readers, inline_runner)
    app = create_app(mounts=[SubAppMount(SEARCH_PREFIX, create_search_app(deps), guard=None)])
    return TestClient(PrincipalLayer(app, principal))


def requested_filter(readers: InMemoryReaders) -> Any:
    [body] = readers.documents.requested_bodies
    query: Any = body["query"]
    return query["bool"]["filter"]


def seed_sources(readers: InMemoryReaders, *source_ids: str) -> None:
    for source_id in source_ids:
        readers.put_source(source_id, connector_type="file_system")
    readers.refresh_search()


def seed_document(readers: InMemoryReaders, **fields: Any) -> None:
    stored: dict[str, Any] = {
        "source_id": "secret",
        "title": "人事評価",
        "index_status": "indexed",
        "content": "本文",
        "truncated": False,
        **fields,
    }
    readers.put_document(DOCUMENT_ID, **stored)


# --- SEP-01 検索 ---


@pytest.mark.parametrize(
    ("requested", "expected"),
    [
        pytest.param([], ["docs", "wiki"], id="no-request"),
        pytest.param(["wiki", "secret"], ["wiki"], id="intersection"),
    ],
)
def test_a_selected_user_searches_only_the_allowed_sources(
    readers: InMemoryReaders,
    inline_runner: InlineRunner,
    requested: list[str],
    expected: list[str],
) -> None:
    seed_sources(readers, "docs", "wiki", "secret")
    client = client_of(readers, inline_runner, selected_principal("wiki", "docs"))

    response = client.get(DOCUMENTS, params={"q": "経費", "source_ids": requested})

    assert response.status_code == 200
    assert requested_filter(readers) == [{"terms": {"source_id": expected}}]


@pytest.mark.parametrize(
    ("allowed", "requested"),
    [
        pytest.param([], [], id="no-permission"),
        pytest.param([], ["secret"], id="no-permission-with-request"),
        pytest.param(["docs"], ["secret", "no-such-source"], id="only-unallowed-ids"),
    ],
)
def test_nothing_visible_is_zero_hits_without_querying_the_store(
    readers: InMemoryReaders,
    inline_runner: InlineRunner,
    allowed: list[str],
    requested: list[str],
) -> None:
    seed_document(readers)
    readers.refresh_search()
    client = client_of(readers, inline_runner, selected_principal(*allowed))

    response = client.get(DOCUMENTS, params={"source_ids": requested, "limit": 5, "offset": 10})

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 5, "offset": 10}
    assert readers.behavior.calls == []


@pytest.mark.parametrize(
    ("principal", "expected_score"),
    [
        pytest.param(ADMIN_PRINCIPAL, 3.5, id="all"),
        pytest.param(selected_principal("docs"), None, id="selected"),
    ],
)
def test_the_score_is_returned_only_to_a_user_who_can_see_all_sources(
    readers: InMemoryReaders,
    inline_runner: InlineRunner,
    principal: Principal,
    expected_score: float | None,
) -> None:
    seed_sources(readers, "docs")
    script_search(readers, [scored_hit(score=3.5)], total=1)
    client = client_of(readers, inline_runner, principal)

    response = client.get(DOCUMENTS, params={"q": "経費"})

    [item] = response.json()["items"]
    assert item["score"] == expected_score


# --- SEP-02 取得 ---


def test_a_selected_user_fetches_a_document_of_an_allowed_source(
    readers: InMemoryReaders, inline_runner: InlineRunner
) -> None:
    seed_sources(readers, "secret")
    seed_document(readers)
    client = client_of(readers, inline_runner, selected_principal("secret"))

    response = client.get(DOCUMENT)

    assert response.status_code == 200
    assert response.json()["content"] == "本文"


@pytest.mark.parametrize(
    "stored_fields",
    [
        pytest.param({}, id="another-source"),
        pytest.param({"source_id": None}, id="unreadable-source-id"),
        pytest.param({"source_id": ["docs"]}, id="source-id-of-a-wrong-type"),
        # 範囲外の文書の形の異常も、503 にして存在を知らせない。
        pytest.param({"truncated": None}, id="unreadable-document-of-another-source"),
    ],
)
def test_a_document_outside_the_access_looks_the_same_as_a_missing_one(
    readers: InMemoryReaders, inline_runner: InlineRunner, stored_fields: dict[str, Any]
) -> None:
    client = client_of(readers, inline_runner, selected_principal("docs"))
    missing = client.get(DOCUMENT)
    seed_document(readers, **stored_fields)

    response = client.get(DOCUMENT)

    assert response.status_code == 404
    assert response.json() == missing.json()
    assert response.json()["error"]["code"] == "document_not_found"


def test_a_user_without_any_permission_cannot_fetch_a_document(
    readers: InMemoryReaders, inline_runner: InlineRunner
) -> None:
    seed_document(readers)
    client = client_of(readers, inline_runner, selected_principal())

    assert client.get(DOCUMENT).status_code == 404


# --- SEP-03 データソース一覧 ---


def test_a_selected_user_lists_only_the_allowed_sources_and_reads_only_their_counts(
    readers: InMemoryReaders, inline_runner: InlineRunner
) -> None:
    seed_sources(readers, "docs", "secret", "wiki")
    client = client_of(readers, inline_runner, selected_principal("wiki", "docs", "gone"))

    response = client.get(SOURCES)

    assert [item["source_id"] for item in response.json()["items"]] == ["docs", "wiki"]
    keys = {call.operation: call.key for call in readers.behavior.calls}
    assert keys["jobs.latest_by_source"] == "docs,wiki"
    assert keys["search_index.count_by_source"] == "docs,wiki"


def test_a_user_without_any_permission_lists_no_sources_and_reads_no_counts(
    readers: InMemoryReaders, inline_runner: InlineRunner
) -> None:
    seed_sources(readers, "docs")
    client = client_of(readers, inline_runner, selected_principal())

    response = client.get(SOURCES)

    assert response.json() == {"items": []}
    assert [call.operation for call in readers.behavior.calls] == ["sources.list_all"]


# --- 権限と `registration_id` の照合 ---


@pytest.mark.parametrize(
    "stored_source",
    [
        pytest.param({"registration_id": "r2"}, id="registered-again"),
        pytest.param({}, id="without-a-registration-id"),
        pytest.param({"registration_id": 1}, id="unreadable-registration-id"),
        pytest.param(None, id="deleted"),
    ],
)
def test_a_grant_that_does_not_match_the_current_registration_shows_nothing_on_every_path(
    readers: InMemoryReaders, inline_runner: InlineRunner, stored_source: dict[str, Any] | None
) -> None:
    if stored_source is not None:
        readers.put_source("secret", connector_type="file_system", **stored_source)
    seed_document(readers)
    readers.refresh_search()
    client = client_of(readers, inline_runner, selected_principal("secret", registration_id="r1"))

    assert client.get(DOCUMENTS).json()["total"] == 0
    assert client.get(DOCUMENT).status_code == 404
    assert client.get(SOURCES).json() == {"items": []}
    assert readers.documents.requested_bodies == []


def test_the_registration_is_checked_without_waiting_for_a_refresh(
    readers: InMemoryReaders, inline_runner: InlineRunner
) -> None:
    seed_sources(readers, "secret")
    # 検索にはまだ古い記録が見えているが、`mget` には登録し直した後の値が返る。
    readers.put_source("secret", connector_type="file_system", registration_id="r2")
    client = client_of(readers, inline_runner, selected_principal("secret"))

    assert client.get(SOURCES).json() == {"items": []}


@pytest.mark.parametrize("path", [DOCUMENTS, DOCUMENT, SOURCES])
def test_a_failure_to_check_the_registration_is_503_and_shows_nothing(
    readers: InMemoryReaders, inline_runner: InlineRunner, path: str
) -> None:
    seed_sources(readers, "secret")
    seed_document(readers)
    readers.fail_document(
        "sources.get_registrations", "secret", Failed("unavailable", "store", "ConnectionError")
    )
    client = client_of(readers, inline_runner, selected_principal("secret"))

    response = client.get(path)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "unavailable"
    assert readers.documents.requested_bodies == []


def test_a_registration_while_the_document_is_being_read_does_not_show_it(
    readers: InMemoryReaders, inline_runner: InlineRunner
) -> None:
    readers.put_source("secret", connector_type="file_system", registration_id="r1")
    seed_document(readers)
    client = client_of(readers, inline_runner, selected_principal("secret", registration_id="r1"))
    # 権限の照合を文書の読み取りより先にすると、古い権限のまま返してしまう。
    readers.behavior.before(
        "documents.get",
        lambda: readers.put_source("secret", connector_type="file_system", registration_id="r2"),
    )

    response = client.get(DOCUMENT)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "document_not_found"


# --- guard の付け忘れ ---


@pytest.mark.parametrize("path", [DOCUMENTS, DOCUMENT, SOURCES])
def test_a_request_without_a_principal_is_an_internal_error_and_reads_nothing(
    readers: InMemoryReaders, inline_runner: InlineRunner, path: str
) -> None:
    seed_document(readers)
    deps = make_search_dependencies(readers, inline_runner)
    app = create_app(mounts=[SubAppMount(SEARCH_PREFIX, create_search_app(deps), guard=None)])
    client = TestClient(app, raise_server_exceptions=False)

    response = client.get(path)

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert readers.behavior.calls == []
