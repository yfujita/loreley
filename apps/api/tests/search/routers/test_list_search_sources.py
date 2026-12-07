"""SEP-03 `GET /sources`(アプリ全体。S 5。SC 13.1・13.2)。

導出(`last_completed_at` など)そのものは `tests/search/derivation`・`tests/search/services` と、
Admin との一致を比べる `tests/contract/test_search_admin_consistency.py` が確かめる。
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from loreley_api.common.results import Ok
from tests.fakes.in_memory_readers import SEARCH_UNAVAILABLE, STORE_UNAVAILABLE, InMemoryReaders
from tests.search.factories import SEARCH_PREFIX, errors_of

SOURCES = f"{SEARCH_PREFIX}/sources"

UNAVAILABLE_BODY = {
    "error": {
        "code": "unavailable",
        "message": "the data store is unavailable",
        "retryable": True,
    }
}

# S 5.2 の項目だけ(`schedule_cron`・TTL・`connector_config`・`job_id`・`stalled` などは返さない)。
SOURCE_KEYS = {
    "source_id",
    "connector_type",
    "description",
    "status",
    "document_count",
    "last_crawl",
    "last_completed_at",
}
LAST_CRAWL_KEYS = {"status", "started_at", "finished_at"}


def seed_source(readers: InMemoryReaders, source_id: str, **fields: Any) -> None:
    defaults: dict[str, Any] = {
        "connector_type": "file_system",
        "connector_config": {"root": "/data/SENTINEL-SECRET-PATH", "token": "SENTINEL-TOKEN"},
        "ttl": 2_592_000,
        "ratio_threshold": 0.2,
        "min_delete_count": 10,
        "schedule_cron": "0 3 * * *",
        "status": "active",
        "updated_at": "2026-11-20T02:00:00.000Z",
    }
    readers.put_source(source_id, **{**defaults, **fields})


def test_the_response_has_exactly_the_documented_keys_and_none_of_the_secret_ones(
    client: TestClient, readers: InMemoryReaders
) -> None:
    seed_source(readers, "docs-share", description="全社共有")
    readers.put_job(
        "job-1",
        source_id="docs-share",
        status="succeeded",
        queued_at="2026-11-22T18:00:00.000Z",
        started_at="2026-11-22T18:00:01.020Z",
        finished_at="2026-11-22T18:10:04.500Z",
        failure_reason=None,
        trigger="manual",
    )
    readers.put_document("a" * 64, source_id="docs-share", index_status="indexed")
    readers.refresh_search()

    response = client.get(SOURCES)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert set(body) == {"items"}
    [item] = body["items"]
    assert set(item) == SOURCE_KEYS
    assert set(item["last_crawl"]) == LAST_CRAWL_KEYS
    assert item == {
        "source_id": "docs-share",
        "connector_type": "file_system",
        "description": "全社共有",
        "status": "active",
        "document_count": 1,
        "last_crawl": {
            "status": "succeeded",
            "started_at": "2026-11-22T18:00:01.020Z",
            "finished_at": "2026-11-22T18:10:04.500Z",
        },
        "last_completed_at": "2026-11-22T18:10:04.500Z",
    }
    for secret in ("SENTINEL-SECRET-PATH", "SENTINEL-TOKEN", "0 3 * * *", "job-1", "manual"):
        assert secret not in response.text


def test_a_source_without_a_crawl_has_null_crawl_fields_and_zero_documents(
    client: TestClient, readers: InMemoryReaders
) -> None:
    seed_source(readers, "new-source")
    readers.refresh_search()

    [item] = client.get(SOURCES).json()["items"]

    assert item["last_crawl"] is None
    assert item["last_completed_at"] is None
    assert item["description"] is None
    assert item["document_count"] == 0


def test_the_items_are_in_ascending_source_id_order_and_deleting_is_returned(
    client: TestClient, readers: InMemoryReaders
) -> None:
    seed_source(readers, "b-source")
    seed_source(readers, "a-source", status="deleting")
    seed_source(readers, "c-source", status="future_status")
    readers.refresh_search()

    items = client.get(SOURCES).json()["items"]

    assert [(item["source_id"], item["status"]) for item in items] == [
        ("a-source", "deleting"),
        ("b-source", "active"),
        ("c-source", "future_status"),
    ]


def test_no_source_is_an_empty_list(client: TestClient) -> None:
    response = client.get(SOURCES)

    assert response.status_code == 200
    assert response.json() == {"items": []}


def test_a_source_with_an_unreadable_required_field_is_excluded(
    client: TestClient, readers: InMemoryReaders
) -> None:
    seed_source(readers, "good")
    seed_source(readers, "bad", connector_type=None)
    readers.refresh_search()

    items = client.get(SOURCES).json()["items"]

    assert [item["source_id"] for item in items] == ["good"]


@pytest.mark.parametrize(
    ("operation", "failure"),
    [
        ("sources.list_all", STORE_UNAVAILABLE),
        ("jobs.latest_by_source", STORE_UNAVAILABLE),
        ("search_index.count_by_source", SEARCH_UNAVAILABLE),
    ],
)
def test_any_failed_read_is_a_503_and_never_a_partial_list(
    client: TestClient, readers: InMemoryReaders, operation: str, failure: Any
) -> None:
    seed_source(readers, "docs")
    readers.refresh_search()
    readers.behavior.inject(operation, failure)

    response = client.get(SOURCES)

    assert response.status_code == 503
    assert response.json() == UNAVAILABLE_BODY


def test_a_count_that_the_reader_returns_is_the_document_count(
    client: TestClient, readers: InMemoryReaders
) -> None:
    seed_source(readers, "docs")
    readers.refresh_search()
    readers.behavior.inject("search_index.count_by_source", Ok({"docs": 1284}))

    [item] = client.get(SOURCES).json()["items"]

    assert item["document_count"] == 1284


def test_an_unknown_parameter_is_a_400_and_nothing_is_read(
    client: TestClient, readers: InMemoryReaders
) -> None:
    response = client.get(SOURCES, params={"q": "docs"})

    assert errors_of(response) == [{"field": "q", "reason": "unknown_field"}]
    assert readers.behavior.calls == []


def test_an_unexpected_exception_is_not_caught_and_becomes_a_500(
    client: TestClient, readers: InMemoryReaders
) -> None:
    readers.behavior.inject("sources.list_all", RuntimeError("bug SENTINEL-DETAIL"))

    response = client.get(SOURCES)

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "internal_error",
            "message": "an internal error occurred",
            "retryable": False,
        }
    }
    assert "SENTINEL-DETAIL" not in response.text


def test_only_get_is_accepted(client: TestClient) -> None:
    for method in (client.post, client.put, client.delete, client.patch):
        response = method(SOURCES)
        assert response.status_code == 405
        assert response.json()["error"]["code"] == "method_not_allowed"
