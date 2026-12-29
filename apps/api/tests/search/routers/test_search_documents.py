"""SEP-01 `GET /documents`(アプリ全体。S 3。SC 13.1・13.5)。

入力の表記・値の規則の細部は `test_request_input.py`・`tests/search/criteria` が確かめる。ここでは、
各 EP の入出力・S 3.6 の対応表の全行・違反の並び・失敗の写像を、HTTP 越しに確かめる。
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from loreley_api.search.query.builder import build_search_body
from tests.fakes.in_memory_readers import (
    SEARCH_TIMEOUT,
    SEARCH_UNAVAILABLE,
    InMemoryReaders,
)
from tests.search.factories import (
    ALL_SOURCES,
    HIGHLIGHT_MARKS,
    SEARCH_PREFIX,
    errors_of,
    scored_hit,
    script_search,
    search_criteria,
)

DOCUMENTS = f"{SEARCH_PREFIX}/documents"

UNAVAILABLE_BODY = {
    "error": {
        "code": "unavailable",
        "message": "the data store is unavailable",
        "retryable": True,
    }
}


def requested_body(readers: InMemoryReaders) -> dict[str, Any]:
    [body] = readers.documents.requested_bodies
    return dict(body)


# --- 200 ---


def test_a_hit_has_exactly_the_documented_items(
    client: TestClient, readers: InMemoryReaders
) -> None:
    script_search(
        readers,
        [
            scored_hit(
                "a" * 64,
                highlight=["経費精算の手順は、"],
                score=3.5,
                summary="要約",
                url="https://wiki.example.com/1",
                path="規程/経費.txt",
            )
        ],
        total=1,
    )

    response = client.get(DOCUMENTS, params={"q": "経費"})

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "items": [
            {
                "document_id": "a" * 64,
                "source_id": "docs",
                "title": "経費精算",
                "digest": ["経費精算の手順は、"],
                "summary": "要約",
                "url": "https://wiki.example.com/1",
                "path": "規程/経費.txt",
                "index_status": "indexed",
                "source_updated_at": "2026-11-20T01:02:03.456Z",
                "score": 3.5,
            }
        ],
        "total": 1,
        "limit": 10,
        "offset": 0,
    }


def test_absent_values_are_null_and_the_keys_are_never_omitted(
    client: TestClient, readers: InMemoryReaders
) -> None:
    script_search(
        readers,
        [scored_hit(index_status="extract_failed", source_updated_at=None)],
        total=1,
    )

    [item] = client.get(DOCUMENTS).json()["items"]

    assert item["digest"] == []
    assert item["summary"] is None
    assert item["url"] is None
    assert item["path"] is None
    assert item["source_updated_at"] is None
    assert item["score"] is None
    assert set(item) == {
        "document_id",
        "source_id",
        "title",
        "digest",
        "summary",
        "url",
        "path",
        "index_status",
        "source_updated_at",
        "score",
    }


def test_an_unknown_index_status_is_returned_as_it_is(
    client: TestClient, readers: InMemoryReaders
) -> None:
    script_search(readers, [scored_hit(index_status="future_status")], total=1)

    [item] = client.get(DOCUMENTS).json()["items"]

    assert item["index_status"] == "future_status"


def test_an_unreadable_row_is_excluded_but_the_total_is_the_number_of_hits(
    client: TestClient, readers: InMemoryReaders
) -> None:
    """`items` が `limit` 未満でも続きがありうる(判定は S 2.6 の式。除外前の `total` を使う)。"""
    script_search(
        readers,
        [scored_hit("a" * 64), scored_hit("b" * 64, source_id=None), scored_hit("c" * 64)],
        total=3,
    )

    body = client.get(DOCUMENTS, params={"limit": 3}).json()

    assert [item["document_id"] for item in body["items"]] == ["a" * 64, "c" * 64]
    assert (body["total"], body["limit"], body["offset"]) == (3, 3, 0)


def test_the_applied_limit_and_offset_are_returned(
    client: TestClient, readers: InMemoryReaders
) -> None:
    script_search(readers, [], total=37)

    body = client.get(DOCUMENTS, params={"limit": "003", "offset": "100"}).json()

    assert body == {"items": [], "total": 37, "limit": 3, "offset": 100}


def test_the_query_sent_to_opensearch_is_built_from_the_validated_input(
    client: TestClient, readers: InMemoryReaders
) -> None:
    client.get(DOCUMENTS, params=[("q", "  ガ  "), ("source_ids", "a"), ("source_ids", "b")])

    expected = build_search_body(
        search_criteria(keyword="ガ", source_ids=("a", "b"), limit=10, offset=0),
        HIGHLIGHT_MARKS,
        ALL_SOURCES,
    )
    assert requested_body(readers) == expected


def test_all_the_parameters_omitted_is_a_keywordless_list_of_the_first_ten(
    client: TestClient, readers: InMemoryReaders
) -> None:
    client.get(DOCUMENTS)

    assert requested_body(readers) == build_search_body(
        search_criteria(), HIGHLIGHT_MARKS, ALL_SOURCES
    )


# --- 400: S 3.6 の対応表の全行 ---

LONG_Q = "あ" * 101
SOURCE_ID_MAX_COUNT_PLUS_ONE = [("source_ids", f"s{i}") for i in range(51)]

# (リクエストのクエリ, 期待する errors[])。表の上から下の行ごとに 1 件以上。
VALIDATION_TABLE: list[tuple[list[tuple[str, str]], list[dict[str, str]]]] = [
    # 未知のパラメータ(予約名を含む)
    ([("mime_types", "pdf")], [{"field": "mime_types", "reason": "unknown_field"}]),
    ([("updated_after", "x")], [{"field": "updated_after", "reason": "unknown_field"}]),
    ([("updated_before", "x")], [{"field": "updated_before", "reason": "unknown_field"}]),
    ([("sort", "score")], [{"field": "sort", "reason": "unknown_field"}]),
    ([("source_ids[]", "a")], [{"field": "source_ids[]", "reason": "unknown_field"}]),
    ([("page", "2")], [{"field": "page", "reason": "unknown_field"}]),
    # `q` の長さ
    ([("q", LONG_Q)], [{"field": "q", "reason": "range"}]),
    # `source_ids` の各要素(空・カンマ区切り・空白・末尾の改行・先頭が記号)
    ([("source_ids", "")], [{"field": "source_ids[0]", "reason": "format"}]),
    ([("source_ids", "a,b")], [{"field": "source_ids[0]", "reason": "format"}]),
    ([("source_ids", "a b")], [{"field": "source_ids[0]", "reason": "format"}]),
    ([("source_ids", "a\n")], [{"field": "source_ids[0]", "reason": "format"}]),
    ([("source_ids", "-a")], [{"field": "source_ids[0]", "reason": "format"}]),
    (
        [("source_ids", "ok"), ("source_ids", "bad one")],
        [{"field": "source_ids[1]", "reason": "format"}],
    ),
    # `source_ids` の要素数
    (SOURCE_ID_MAX_COUNT_PLUS_ONE, [{"field": "source_ids", "reason": "range"}]),
    # `limit` の表記
    ([("limit", "abc")], [{"field": "limit", "reason": "type"}]),
    ([("limit", "")], [{"field": "limit", "reason": "type"}]),
    # `limit` の範囲
    ([("limit", "0")], [{"field": "limit", "reason": "range"}]),
    ([("limit", "-1")], [{"field": "limit", "reason": "range"}]),
    ([("limit", "101")], [{"field": "limit", "reason": "range"}]),
    # `offset` の表記・範囲(負数・int64 超)
    ([("offset", "abc")], [{"field": "offset", "reason": "type"}]),
    ([("offset", "")], [{"field": "offset", "reason": "type"}]),
    ([("offset", "-1")], [{"field": "offset", "reason": "range"}]),
    ([("offset", "9223372036854775808")], [{"field": "offset", "reason": "range"}]),
    ([("offset", "99999999999999999999")], [{"field": "offset", "reason": "range"}]),
    # `offset + limit`
    ([("limit", "100"), ("offset", "9950")], [{"field": "offset", "reason": "range"}]),
    ([("limit", "1"), ("offset", "10000")], [{"field": "offset", "reason": "range"}]),
]


@pytest.mark.parametrize(("query", "expected_errors"), VALIDATION_TABLE)
def test_every_row_of_the_validation_table_is_a_400_and_nothing_reaches_opensearch(
    client: TestClient,
    readers: InMemoryReaders,
    query: list[tuple[str, str]],
    expected_errors: list[dict[str, str]],
) -> None:
    response = client.get(DOCUMENTS, params=query)

    assert errors_of(response) == expected_errors
    assert response.json()["error"] == {
        "code": "invalid_request",
        "message": "the request is invalid",
        "retryable": False,
        "details": {"errors": expected_errors},
    }
    assert readers.behavior.calls == []


@pytest.mark.parametrize(
    "query",
    [
        [("q", "あ" * 100)],
        [("source_ids", f"s{i}") for i in range(50)],
        [("limit", "100"), ("offset", "9900")],
        [("limit", "1"), ("offset", "9999")],
    ],
)
def test_the_boundary_values_are_accepted(client: TestClient, query: list[tuple[str, str]]) -> None:
    assert client.get(DOCUMENTS, params=query).status_code == 200


def test_all_the_violations_are_returned_in_the_order_of_the_spec(client: TestClient) -> None:
    """S 3.7 の例 5 の並び(`unknown_field` が先、続いてパラメータの定義順)。"""
    response = client.get(
        DOCUMENTS,
        params=[("sort", "score"), ("source_ids", "Docs Share"), ("limit", "abc"), ("zzz", "1")],
    )

    assert errors_of(response) == [
        {"field": "sort", "reason": "unknown_field"},
        {"field": "zzz", "reason": "unknown_field"},
        {"field": "source_ids[0]", "reason": "format"},
        {"field": "limit", "reason": "type"},
    ]


def test_the_violations_follow_the_definition_order_of_the_parameters(client: TestClient) -> None:
    response = client.get(
        DOCUMENTS,
        params=[
            ("offset", "-1"),
            ("limit", "0"),
            ("source_ids", "a b"),
            ("source_ids", "c d"),
            ("q", LONG_Q),
        ],
    )

    assert errors_of(response) == [
        {"field": "q", "reason": "range"},
        {"field": "source_ids[0]", "reason": "format"},
        {"field": "source_ids[1]", "reason": "format"},
        {"field": "limit", "reason": "range"},
        {"field": "offset", "reason": "range"},
    ]


def test_the_window_check_is_made_only_when_offset_and_limit_are_both_valid(
    client: TestClient,
) -> None:
    """`offset + limit` は、ともに単独で有効なときだけ検査する(S 2.4)。"""
    for query, expected in [
        ({"limit": "abc", "offset": "10000"}, [{"field": "limit", "reason": "type"}]),
        ({"limit": "0", "offset": "10000"}, [{"field": "limit", "reason": "range"}]),
        ({"limit": "100", "offset": "abc"}, [{"field": "offset", "reason": "type"}]),
        ({"limit": "100", "offset": "-5"}, [{"field": "offset", "reason": "range"}]),
    ]:
        assert errors_of(client.get(DOCUMENTS, params=query)) == expected


def test_the_input_values_are_never_in_a_400_response(client: TestClient) -> None:
    response = client.get(
        DOCUMENTS, params={"q": LONG_Q, "source_ids": "BAD-VALUE bad", "limit": "VALUE-abc"}
    )

    assert response.status_code == 400
    assert "BAD-VALUE" not in response.text
    assert "VALUE-abc" not in response.text
    assert LONG_Q not in response.text


# --- 失敗の写像 ---


@pytest.mark.parametrize("failure", [SEARCH_UNAVAILABLE, SEARCH_TIMEOUT])
def test_a_failed_read_is_a_503_with_the_fixed_body(
    client: TestClient, readers: InMemoryReaders, failure: Any
) -> None:
    readers.behavior.inject("documents.search", failure)

    response = client.get(DOCUMENTS, params={"q": "経費"})

    assert response.status_code == 503
    assert response.json() == UNAVAILABLE_BODY
    assert response.headers["cache-control"] == "no-store"


def test_an_unexpected_exception_is_not_caught_and_becomes_a_500(
    client: TestClient, readers: InMemoryReaders
) -> None:
    readers.behavior.inject("documents.search", RuntimeError("bug SENTINEL-DETAIL"))

    response = client.get(DOCUMENTS)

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
        response = method(DOCUMENTS)
        assert response.status_code == 405
        assert response.json()["error"]["code"] == "method_not_allowed"
