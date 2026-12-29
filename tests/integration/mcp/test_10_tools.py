"""3 つの Tool を、実 `mcp` → 実 `api` → 実 OpenSearch の経路で呼ぶ。"""

import pytest

from conftest import CONNECTION_SETTING_MARKER, SOURCE_DESCRIPTION, Corpus
from support import McpUser, error_text

SEARCH_ITEM_KEYS = {"document_id", "source_id", "title", "digest", "summary"}
SOURCE_ITEM_KEYS = {
    "source_id",
    "connector_type",
    "description",
    "status",
    "document_count",
    "last_crawl",
    "last_completed_at",
}


def test_a_japanese_search_finds_the_matching_document(corpus: Corpus, user: McpUser) -> None:
    result = user.call_successfully(
        "search_documents", {"query": "経費 精算", "source_ids": [corpus.source_id]}
    )

    assert [item["document_id"] for item in result["items"]] == [corpus.expense_id]
    (item,) = result["items"]
    assert set(item) == SEARCH_ITEM_KEYS
    assert item["title"] == "経費精算の手引き"
    assert "経費" in "".join(item["digest"])
    assert result["total"] == 1
    assert result["next_offset"] is None
    assert result["size_limited"] is False


def test_reading_in_ranges_restores_the_whole_body(corpus: Corpus, user: McpUser) -> None:
    parts: list[str] = []
    offset: int | None = 0
    while offset is not None:
        result = user.call_successfully(
            "get_document", {"document_id": corpus.long_id, "offset": offset}
        )
        assert result["offset"] == offset
        assert result["total_length"] == len(corpus.long_content)
        parts.append(result["content"])
        offset = result["next_offset"]

    assert len(parts) >= 3
    assert "".join(parts) == corpus.long_content


def test_a_query_of_101_characters_is_reported_as_invalid(corpus: Corpus, user: McpUser) -> None:
    result = user.call_tool("search_documents", {"query": "あ" * 101})

    assert result.is_error is True
    assert "Invalid arguments: query (range). Use at most 100 characters." in error_text(result)


@pytest.mark.parametrize(
    "query",
    [
        "経費の精算" * 20,
        # パーセント符号化で 1 文字が 12 バイトになる、要求が最も長くなる入力。
        "😀" * 100,
    ],
    ids=["japanese", "supplementary"],
)
def test_the_largest_valid_search_request_reaches_the_search_api(
    corpus: Corpus, user: McpUser, query: str
) -> None:
    """100 文字の `query` と、256 文字 x 50 件の `source_ids`。"""
    source_ids = [f"s{number:02d}".ljust(256, "x") for number in range(50)]
    assert len(query) == 100

    result = user.call_successfully("search_documents", {"query": query, "source_ids": source_ids})

    assert result["items"] == []
    assert result["total"] == 0


def test_a_missing_document_is_reported_as_not_found(corpus: Corpus, user: McpUser) -> None:
    result = user.call_tool("get_document", {"document_id": "0" * 64})

    assert result.is_error is True
    assert "The document was not found." in error_text(result)


def test_the_source_list_shows_the_source_without_connection_settings(
    corpus: Corpus, user: McpUser
) -> None:
    result = user.call_tool("list_sources")

    assert result.is_error is False, error_text(result)
    assert CONNECTION_SETTING_MARKER not in result.model_dump_json()
    items = {item["source_id"]: item for item in result.structured_content["items"]}
    item = items[corpus.source_id]
    assert set(item) == SOURCE_ITEM_KEYS
    assert item["connector_type"] == "file_system"
    assert item["description"] == SOURCE_DESCRIPTION
    assert item["document_count"] == corpus.num_documents
