"""SEP-02 `GET /documents/{document_id}`(アプリ全体。S 4。SC 13.1・13.5)。

切り出し・`index_status` と `content` の組み合わせの判定そのものは、`tests/search/derivation` が
確かめる。ここでは、HTTP 越しの入出力・S 4.5 の対応表の全行・404・503 を確かめる。
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.fakes.in_memory_readers import SEARCH_TIMEOUT, SEARCH_UNAVAILABLE, InMemoryReaders
from tests.search.factories import DOCUMENT_ID, SEARCH_PREFIX, errors_of

DOCUMENT = f"{SEARCH_PREFIX}/documents/{DOCUMENT_ID}"

UNAVAILABLE_BODY = {
    "error": {
        "code": "unavailable",
        "message": "the data store is unavailable",
        "retryable": True,
    }
}
NOT_FOUND_BODY = {
    "error": {
        "code": "document_not_found",
        "message": "the document is not found",
        "retryable": False,
    }
}


def seed_document(readers: InMemoryReaders, **fields: Any) -> None:
    stored: dict[str, Any] = {
        "source_id": "docs",
        "title": "経費精算",
        "url": "https://wiki.example.com/expense",
        "path": "規程/経費.txt",
        "index_status": "indexed",
        "content": "0123456789",
        "truncated": False,
    }
    stored.update(fields)
    readers.put_document(DOCUMENT_ID, **stored)


# --- 200 ---


def test_the_defaults_return_the_head_of_the_content_with_the_documented_items(
    client: TestClient, readers: InMemoryReaders
) -> None:
    seed_document(readers)

    response = client.get(DOCUMENT)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "document_id": DOCUMENT_ID,
        "source_id": "docs",
        "title": "経費精算",
        "url": "https://wiki.example.com/expense",
        "path": "規程/経費.txt",
        "index_status": "indexed",
        "content": "0123456789",
        "offset": 0,
        "length": 10,
        "total_length": 10,
        "next_offset": None,
        "truncated": False,
    }


def test_a_range_is_cut_in_code_points_and_the_next_offset_continues_it(
    client: TestClient, readers: InMemoryReaders
) -> None:
    seed_document(readers, content="a\U0001f600b" + "c" * 7)  # 絵文字は 1 コードポイント

    first = client.get(DOCUMENT, params={"max_length": 3}).json()
    second = client.get(DOCUMENT, params={"offset": first["next_offset"], "max_length": 3}).json()

    assert (first["content"], first["length"], first["next_offset"]) == ("a\U0001f600b", 3, 3)
    assert (second["content"], second["offset"], second["next_offset"]) == ("ccc", 3, 6)
    assert first["total_length"] == second["total_length"] == 10


def test_an_offset_past_the_end_is_an_empty_content_and_the_stored_truncated_flag(
    client: TestClient, readers: InMemoryReaders
) -> None:
    seed_document(readers, truncated=True)

    body = client.get(DOCUMENT, params={"offset": 10}).json()

    assert body["content"] == ""
    assert (body["offset"], body["length"], body["total_length"]) == (10, 0, 10)
    assert body["next_offset"] is None
    assert body["truncated"] is True


def test_an_extract_failed_document_has_no_content_and_a_null_total_length(
    client: TestClient, readers: InMemoryReaders
) -> None:
    seed_document(readers, index_status="extract_failed", content=None, url=None)

    body = client.get(DOCUMENT, params={"offset": 5}).json()

    assert body["index_status"] == "extract_failed"
    assert body["content"] is None
    assert (body["offset"], body["length"]) == (5, 0)
    assert (body["total_length"], body["next_offset"]) == (None, None)
    assert body["url"] is None


def test_an_empty_content_is_a_200_with_a_zero_length(
    client: TestClient, readers: InMemoryReaders
) -> None:
    seed_document(readers, content="")

    body = client.get(DOCUMENT).json()

    assert (body["content"], body["length"], body["total_length"]) == ("", 0, 0)


def test_the_document_is_read_once_by_its_id(client: TestClient, readers: InMemoryReaders) -> None:
    seed_document(readers)

    client.get(DOCUMENT, params={"offset": 1, "max_length": 2})

    [call] = readers.behavior.calls_of("documents.get")
    assert call.key == DOCUMENT_ID


# --- 400: S 4.5 の対応表の全行 ---

VALIDATION_TABLE: list[tuple[str, list[tuple[str, str]], list[dict[str, str]]]] = [
    ("ABC", [], [{"field": "document_id", "reason": "format"}]),
    ("A" * 64, [], [{"field": "document_id", "reason": "format"}]),
    (DOCUMENT_ID, [("sort", "x")], [{"field": "sort", "reason": "unknown_field"}]),
    (DOCUMENT_ID, [("mime_types", "x")], [{"field": "mime_types", "reason": "unknown_field"}]),
    (DOCUMENT_ID, [("offset", "abc")], [{"field": "offset", "reason": "type"}]),
    (DOCUMENT_ID, [("offset", "")], [{"field": "offset", "reason": "type"}]),
    (DOCUMENT_ID, [("offset", "-1")], [{"field": "offset", "reason": "range"}]),
    (DOCUMENT_ID, [("offset", "9223372036854775808")], [{"field": "offset", "reason": "range"}]),
    (DOCUMENT_ID, [("offset", "99999999999999999999")], [{"field": "offset", "reason": "range"}]),
    (DOCUMENT_ID, [("max_length", "abc")], [{"field": "max_length", "reason": "type"}]),
    (DOCUMENT_ID, [("max_length", "")], [{"field": "max_length", "reason": "type"}]),
    (DOCUMENT_ID, [("max_length", "0")], [{"field": "max_length", "reason": "range"}]),
    (DOCUMENT_ID, [("max_length", "-1")], [{"field": "max_length", "reason": "range"}]),
    (DOCUMENT_ID, [("max_length", "100001")], [{"field": "max_length", "reason": "range"}]),
]


@pytest.mark.parametrize(("document_id", "query", "expected_errors"), VALIDATION_TABLE)
def test_every_row_of_the_validation_table_is_a_400_and_nothing_reaches_opensearch(
    client: TestClient,
    readers: InMemoryReaders,
    document_id: str,
    query: list[tuple[str, str]],
    expected_errors: list[dict[str, str]],
) -> None:
    response = client.get(f"{SEARCH_PREFIX}/documents/{document_id}", params=query)

    assert errors_of(response) == expected_errors
    assert response.json()["error"] == {
        "code": "invalid_request",
        "message": "the request is invalid",
        "retryable": False,
        "details": {"errors": expected_errors},
    }
    assert readers.behavior.calls == []


def test_the_boundary_values_are_accepted(client: TestClient, readers: InMemoryReaders) -> None:
    seed_document(readers)

    for query in [
        {"max_length": "1"},
        {"max_length": "100000"},
        {"offset": "0"},
        {"offset": "9223372036854775807"},
    ]:
        assert client.get(DOCUMENT, params=query).status_code == 200


def test_all_the_violations_are_returned_in_the_order_of_the_spec(client: TestClient) -> None:
    """パス → 未知のパラメータ → `offset` → `max_length`(S 4.5)。"""
    response = client.get(
        f"{SEARCH_PREFIX}/documents/ABC",
        params=[("max_length", "0"), ("zzz", "1"), ("offset", "-1")],
    )

    assert errors_of(response) == [
        {"field": "document_id", "reason": "format"},
        {"field": "zzz", "reason": "unknown_field"},
        {"field": "offset", "reason": "range"},
        {"field": "max_length", "reason": "range"},
    ]


def test_the_offset_is_not_compared_with_the_length_of_the_content(
    client: TestClient, readers: InMemoryReaders
) -> None:
    """本文の長さを超える `offset` は範囲違反ではなく、空の本文(S 4.5・4.3)。"""
    seed_document(readers)

    assert client.get(DOCUMENT, params={"offset": 1_000_000}).status_code == 200


# --- 404・503 ---


def test_a_missing_document_is_a_404_with_the_fixed_body_that_has_no_id(
    client: TestClient,
) -> None:
    response = client.get(DOCUMENT)

    assert response.status_code == 404
    assert response.json() == NOT_FOUND_BODY
    assert DOCUMENT_ID not in response.text
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("failure", [SEARCH_UNAVAILABLE, SEARCH_TIMEOUT])
def test_a_failed_read_is_a_503_with_the_fixed_body(
    client: TestClient, readers: InMemoryReaders, failure: Any
) -> None:
    seed_document(readers)
    readers.behavior.inject("documents.get", failure)

    response = client.get(DOCUMENT)

    assert response.status_code == 503
    assert response.json() == UNAVAILABLE_BODY


def test_a_document_with_an_unreadable_shape_is_a_503_and_not_a_partial_200(
    client: TestClient, readers: InMemoryReaders
) -> None:
    """`indexed` なのに本文が文字列でない(S 4.2 の表)。ERROR ログは `services` のテストの対象。"""
    seed_document(readers, content=12345)

    response = client.get(DOCUMENT)

    assert response.status_code == 503
    assert response.json() == UNAVAILABLE_BODY


def test_an_unexpected_exception_is_not_caught_and_becomes_a_500(
    client: TestClient, readers: InMemoryReaders
) -> None:
    readers.behavior.inject("documents.get", RuntimeError("bug SENTINEL-DETAIL"))

    response = client.get(DOCUMENT)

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
        response = method(DOCUMENT)
        assert response.status_code == 405
        assert response.json()["error"]["code"] == "method_not_allowed"


def test_a_trailing_slash_is_a_json_404_not_a_redirect(client: TestClient) -> None:
    response = client.get(f"{DOCUMENT}/", follow_redirects=False)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
