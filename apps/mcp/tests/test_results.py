import json
from typing import Any

import pytest
from pydantic import BaseModel

from loreley_mcp.results import (
    DocumentTooLargeError,
    ItemTooLargeError,
    build_document_result,
    build_list_sources_result,
    build_search_result,
)
from loreley_mcp.search_api import DocumentContent, SearchPage, SourceList

SUPPLEMENTARY_CHAR = "\U0001f600"


def search_item(**overrides: Any) -> dict[str, Any]:
    return {
        "document_id": "a" * 64,
        "source_id": "handbook",
        "title": "手引き",
        "digest": ["抜粋"],
        "summary": None,
        "url": "https://example.test/a",
        "path": "a.md",
        "index_status": "indexed",
        "source_updated_at": None,
        "score": 1.0,
        "unknown": "UNKNOWN",
    } | overrides


def search_page(
    items: list[dict[str, Any]], *, total: int = 100, limit: int = 10, offset: int = 0
) -> SearchPage:
    return SearchPage.model_validate(
        {"items": items, "total": total, "limit": limit, "offset": offset, "unknown": 1}
    )


def source_item(**overrides: Any) -> dict[str, Any]:
    return {
        "source_id": "handbook",
        "connector_type": "filesystem",
        "description": "説明",
        "status": "active",
        "document_count": 1,
        "last_crawl": {"status": "completed", "started_at": None, "finished_at": None},
        "last_completed_at": None,
    } | overrides


def source_list(items: list[dict[str, Any]]) -> SourceList:
    return SourceList.model_validate({"items": items})


def document(**overrides: Any) -> DocumentContent:
    content = overrides.get("content", "本文")
    return DocumentContent.model_validate(
        {
            "document_id": "a" * 64,
            "source_id": "handbook",
            "title": "手引き",
            "url": None,
            "path": "a.md",
            "index_status": "indexed",
            "content": content,
            "offset": 0,
            "length": len(content or ""),
            "total_length": 50_000,
            "next_offset": None,
            "truncated": False,
        }
        | overrides
    )


def num_json_chars(result: BaseModel) -> int:
    return len(json.dumps(result.model_dump(), ensure_ascii=False, separators=(",", ":")))


def document_with_result_chars(num_chars: int, **overrides: Any) -> DocumentContent:
    """本文を足して、応答全体の JSON がちょうど `num_chars` 文字になる文書。"""
    overrides = {"length": 0} | overrides
    padding = num_chars - num_json_chars(document(content="", **overrides))
    return document(content="x" * padding, **overrides)


# --- 返す項目 ----------------------------------------------------------------------


def test_search_returns_only_the_listed_fields() -> None:
    result = build_search_result(search_page([search_item()])).model_dump()

    assert set(result) == {"items", "total", "limit", "offset", "next_offset", "size_limited"}
    assert set(result["items"][0]) == {"document_id", "source_id", "title", "digest", "summary"}


def test_document_returns_only_the_listed_fields() -> None:
    result = build_document_result(document(unknown="UNKNOWN")).model_dump()

    assert set(result) == {
        "document_id",
        "source_id",
        "title",
        "url",
        "path",
        "index_status",
        "content",
        "offset",
        "length",
        "total_length",
        "next_offset",
        "truncated",
    }


def test_sources_returns_only_the_listed_fields() -> None:
    item = source_item(connector_config={"password": "SECRET"})
    item["last_crawl"]["job_id"] = "JOB"

    result = build_list_sources_result(source_list([item]), offset=0).model_dump()

    assert set(result) == {"items", "total", "offset", "next_offset", "size_limited"}
    assert set(result["items"][0]) == {
        "source_id",
        "connector_type",
        "description",
        "status",
        "document_count",
        "last_crawl",
        "last_completed_at",
    }
    assert set(result["items"][0]["last_crawl"]) == {"status", "started_at", "finished_at"}


# --- next_offset -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("total", "limit", "offset", "next_offset"),
    [
        (100, 10, 0, 10),
        (20, 10, 10, None),
        (21, 10, 10, 20),
        (20_000, 10, 9980, 9990),
        (20_000, 10, 9990, None),
    ],
)
def test_search_next_offset(total: int, limit: int, offset: int, next_offset: int | None) -> None:
    result = build_search_result(
        search_page([search_item()], total=total, limit=limit, offset=offset)
    )

    assert (result.next_offset, result.size_limited) == (next_offset, False)


def test_search_returns_only_the_leading_items_that_fit() -> None:
    items = [search_item(title=str(n), digest=["x" * 300] * 3) for n in range(20)]

    result = build_search_result(search_page(items, limit=20, offset=40))

    count = len(result.items)
    assert 0 < count < 20
    assert [item.title for item in result.items] == [str(n) for n in range(count)]
    assert (result.next_offset, result.size_limited) == (40 + count, True)
    assert num_json_chars(result) <= 16_000
    one_more = search_page(items[: count + 1], limit=20, offset=40)
    assert len(build_search_result(one_more).items) == count


@pytest.mark.parametrize(("offset", "returned", "total"), [(0, 3, 3), (1, 2, 3), (3, 0, 3)])
def test_sources_start_at_offset(offset: int, returned: int, total: int) -> None:
    result = build_list_sources_result(source_list([source_item()] * 3), offset=offset)

    assert (len(result.items), result.total, result.next_offset, result.size_limited) == (
        returned,
        total,
        None,
        False,
    )


def test_sources_returns_only_the_items_that_fit() -> None:
    items = [source_item(source_id=str(n), description="x" * 1000) for n in range(40)]

    result = build_list_sources_result(source_list(items), offset=5)

    count = len(result.items)
    assert 0 < count < 35
    assert result.items[0].source_id == "5"
    assert (result.total, result.next_offset, result.size_limited) == (40, 5 + count, True)


@pytest.mark.parametrize("num_following", [0, 1])
def test_a_single_search_item_over_the_budget_is_an_error(num_following: int) -> None:
    items = [search_item(summary="x" * 16_000)] + [search_item()] * num_following

    with pytest.raises(ItemTooLargeError) as raised:
        build_search_result(search_page(items, offset=7))

    assert raised.value.offset == 7


def test_a_single_source_over_the_budget_is_an_error() -> None:
    items = [source_item(), source_item(description="x" * 16_000)]

    with pytest.raises(ItemTooLargeError) as raised:
        build_list_sources_result(source_list(items), offset=1)

    assert raised.value.offset == 1


# --- 応答の大きさ --------------------------------------------------------------------


def test_the_budget_is_16000() -> None:
    build_document_result(document_with_result_chars(16_000))

    with pytest.raises(DocumentTooLargeError) as raised:
        build_document_result(document_with_result_chars(16_001))

    assert raised.value.fits_with_shorter_content


@pytest.mark.parametrize(("char", "weight"), [("￿", 1), ("\U00010000", 4)])
def test_a_character_outside_the_bmp_weighs_4(char: str, weight: int) -> None:
    """本文の先頭 1 文字を差し替え、残りの予算がちょうどになる境界を調べる。"""

    def with_char(result_chars: int) -> DocumentContent:
        base = document_with_result_chars(result_chars)
        return base.model_copy(update={"content": char + base.content[1:]})

    build_document_result(with_char(16_000 - (weight - 1)))
    with pytest.raises(DocumentTooLargeError):
        build_document_result(with_char(16_000 - (weight - 1) + 1))


def test_offsets_stay_in_code_points_and_max_length_3000_fits() -> None:
    def emoji_document(num_chars: int) -> DocumentContent:
        return document(content=SUPPLEMENTARY_CHAR * num_chars, next_offset=num_chars)

    with pytest.raises(DocumentTooLargeError) as raised:
        build_document_result(emoji_document(10_000))
    assert raised.value.fits_with_shorter_content

    result = build_document_result(emoji_document(3000))
    assert (result.length, result.next_offset, len(result.content)) == (3000, 3000, 3000)


@pytest.mark.parametrize("content", ["本文" * 100, None])
def test_a_document_whose_other_fields_exceed_the_budget(content: str | None) -> None:
    with pytest.raises(DocumentTooLargeError) as raised:
        build_document_result(document(content=content, path="x" * 16_000))

    assert not raised.value.fits_with_shorter_content


# --- 文字の置換 ----------------------------------------------------------------------

UNSAFE_CHARS = [
    *map(chr, [0x00, 0x08, 0x0B, 0x0C, 0x0E, 0x1B, 0x1F, 0x7F, 0x85, 0x9F]),
    *map(chr, [0x202A, 0x202E, 0x2066, 0x2069, 0xE0000, 0xE0041, 0xE007F]),
]
KEPT_CHARS = [*"\t\n\r ", *map(chr, [0xA0, 0x200B, 0x200D, 0x2029, 0x202F, 0x2065, 0x206A, 0xAD])]


@pytest.mark.parametrize("char", UNSAFE_CHARS, ids=ascii)
def test_an_unsafe_character_is_replaced_one_for_one(char: str) -> None:
    result = build_document_result(document(content=f"a{char}b"))

    assert result.content == "a\ufffdb"


@pytest.mark.parametrize("char", KEPT_CHARS, ids=ascii)
def test_other_characters_are_kept(char: str) -> None:
    assert build_document_result(document(content=char)).content == char


def test_every_string_of_every_result_is_replaced() -> None:
    bad = "\x1b"
    results = [
        build_search_result(
            search_page([search_item(title=bad, digest=[bad], summary=bad, source_id=bad)])
        ),
        build_document_result(document(title=bad, url=bad, path=bad, content=bad)),
        build_list_sources_result(
            source_list(
                [
                    source_item(
                        description=bad,
                        status=bad,
                        last_crawl={"status": bad, "started_at": bad, "finished_at": bad},
                    )
                ]
            ),
            offset=0,
        ),
    ]

    for result in results:
        dumped = json.dumps(result.model_dump(), ensure_ascii=False)
        assert "\\u001b" not in dumped
        assert "\ufffd" in dumped


def test_the_weight_is_measured_after_replacement() -> None:
    """Unicode タグは置換すると重み 1 になるので、置換後で数えれば収まる。"""
    result = build_document_result(document(content="\U000e0041" * 10_000))

    assert result.content == "\ufffd" * 10_000
