"""検索ヒット・取得結果の読み方(SC 7.1・13.1。S 2.6・4.2 の表)。

`_source` の欠落と `null` は同じ「なし」。契約で非 null の項目が読めない(キーなし・型違い)
ときは、読めなかった項目名だけを持つ `UnreadableRecord`(値は持たない)。
"""

import pytest

from loreley_api.search.base.models import DocumentContent, SearchHit, UnreadableRecord
from loreley_api.search.derivation.document_view import (
    read_document_content,
    read_search_hit,
)
from tests.search.factories import HIGHLIGHT_MARKS, marked

DOCUMENT_ID = "a" * 64


def indexed_source(**overrides: object) -> dict[str, object]:
    source: dict[str, object] = {
        "source_id": "docs-share",
        "title": "経費精算の手順",
        "url": "https://wiki.example.com/pages/1001",
        "path": "規程/経費.txt",
        "index_status": "indexed",
        "summary": "経費精算の申請から承認、振り込みまでの手順をまとめた文書。",
        "source_updated_at": "2026-11-20T01:02:03.456Z",
        "truncated": False,
        "content": "経費精算の手順\n\n1. 申請書を作成する。",
    }
    source.update(overrides)
    return source


def without(source: dict[str, object], *keys: str) -> dict[str, object]:
    return {name: value for name, value in source.items() if name not in keys}


# --- 検索ヒット(SEP-01) ---


def read_hit(
    source: dict[str, object], *, highlight: tuple[str, ...] = (), score: float | None = 1.5
):
    return read_search_hit(
        DOCUMENT_ID, source, highlight=highlight, marks=HIGHLIGHT_MARKS, score=score
    )


def test_an_indexed_hit_has_every_field_of_the_response() -> None:
    hit = read_hit(indexed_source(), highlight=("断片 1", "断片 2"), score=31.4268)

    assert hit == SearchHit(
        document_id=DOCUMENT_ID,
        source_id="docs-share",
        title="経費精算の手順",
        digest=("断片 1", "断片 2"),
        summary="経費精算の申請から承認、振り込みまでの手順をまとめた文書。",
        url="https://wiki.example.com/pages/1001",
        path="規程/経費.txt",
        index_status="indexed",
        source_updated_at="2026-11-20T01:02:03.456Z",
        score=31.4268,
    )


def test_the_marks_in_the_highlight_are_removed_from_the_digest() -> None:
    hit = read_hit(indexed_source(), highlight=(marked("経費の", "精算", "手順"), "当たりなし"))

    assert isinstance(hit, SearchHit)
    assert hit.digest == ("経費の精算手順", "当たりなし")


def test_a_long_fragment_is_cut_to_the_maximum_length_around_the_hit() -> None:
    fragment = marked("あ" * 1_000, "当たり", "い" * 1_000)

    hit = read_hit(indexed_source(), highlight=(fragment,))

    assert isinstance(hit, SearchHit)
    [digest] = hit.digest
    assert len(digest) == 300
    assert "当たり" in digest


def test_the_content_in_the_source_is_not_part_of_the_hit() -> None:
    """一覧は本文を返さない(`content` を除外して読む。ここに来ても使わない)。"""
    hit = read_hit(indexed_source())

    assert isinstance(hit, SearchHit)
    assert "content" not in {name for name in vars(hit)}


def test_an_extract_failed_hit_has_an_empty_digest_and_no_summary() -> None:
    source = without(indexed_source(index_status="extract_failed"), "content", "summary")

    hit = read_hit(source, highlight=())

    assert isinstance(hit, SearchHit)
    assert hit.index_status == "extract_failed"
    assert hit.digest == ()
    assert hit.summary is None


def test_a_keyword_less_hit_has_no_score() -> None:
    hit = read_hit(indexed_source(), score=None)

    assert isinstance(hit, SearchHit)
    assert hit.score is None


@pytest.mark.parametrize("key", ["url", "path", "summary", "source_updated_at"])
def test_a_missing_key_and_a_null_are_the_same_none_for_the_nullable_fields(key: str) -> None:
    missing = read_hit(without(indexed_source(), key))
    null = read_hit(indexed_source(**{key: None}))

    assert isinstance(missing, SearchHit)
    assert missing == null
    assert getattr(missing, key) is None


@pytest.mark.parametrize("value", [None, 123, ["a"]])
def test_a_missing_or_unreadable_title_becomes_an_empty_string(value: object) -> None:
    hit = read_hit(indexed_source(title=value))

    assert isinstance(hit, SearchHit)
    assert hit.title == ""
    assert read_hit(without(indexed_source(), "title")) == hit


def test_an_empty_title_stays_empty() -> None:
    hit = read_hit(indexed_source(title=""))

    assert isinstance(hit, SearchHit)
    assert hit.title == ""


@pytest.mark.parametrize("key", ["url", "path", "summary"])
def test_an_empty_string_is_none_and_a_blank_string_is_kept_in_a_hit(key: str) -> None:
    """S 2.6: 空は「持たない」ので null。空白だけの文字列は変えない。"""
    empty = read_hit(indexed_source(**{key: ""}))
    blank = read_hit(indexed_source(**{key: " "}))

    assert isinstance(empty, SearchHit)
    assert getattr(empty, key) is None
    assert isinstance(blank, SearchHit)
    assert getattr(blank, key) == " "


@pytest.mark.parametrize("key", ["url", "path", "summary"])
def test_a_wrong_typed_nullable_text_field_is_none(key: str) -> None:
    hit = read_hit(indexed_source(**{key: 123}))

    assert isinstance(hit, SearchHit)
    assert getattr(hit, key) is None


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2026-11-20T10:02:03.456+09:00", "2026-11-20T01:02:03.456Z"),
        ("2026-11-20T01:02:03Z", "2026-11-20T01:02:03.000Z"),
        ("not a date", None),
        ("2026-11-20T01:02:03", None),
        (1_700_000_000_000, None),
    ],
)
def test_the_source_updated_at_is_a_utc_millisecond_string_or_none(
    value: object, expected: str | None
) -> None:
    hit = read_hit(indexed_source(source_updated_at=value))

    assert isinstance(hit, SearchHit)
    assert hit.source_updated_at == expected


@pytest.mark.parametrize("status", ["pending_index", "archived", "", "INDEXED"])
def test_an_unknown_index_status_string_is_returned_as_it_is(status: str) -> None:
    """列挙値の追加は互換で、除外しない(S 2.6。SAPI-P-45 (c))。"""
    hit = read_hit(indexed_source(index_status=status))

    assert isinstance(hit, SearchHit)
    assert hit.index_status == status


@pytest.mark.parametrize(
    ("overrides", "dropped", "expected_names"),
    [
        ({"source_id": None}, (), ("source_id",)),
        ({"source_id": 5}, (), ("source_id",)),
        ({}, ("source_id",), ("source_id",)),
        ({"index_status": None}, (), ("index_status",)),
        ({"index_status": ["indexed"]}, (), ("index_status",)),
        ({}, ("index_status",), ("index_status",)),
        ({"source_id": 1, "index_status": 2}, (), ("source_id", "index_status")),
        ({}, ("source_id", "index_status"), ("source_id", "index_status")),
    ],
)
def test_a_hit_without_a_readable_source_id_or_index_status_is_unreadable(
    overrides: dict[str, object], dropped: tuple[str, ...], expected_names: tuple[str, ...]
) -> None:
    source = without(indexed_source(**overrides), *dropped)

    result = read_hit(source)

    assert isinstance(result, UnreadableRecord)
    assert result.record_id == DOCUMENT_ID
    assert result.field_names == expected_names


def test_an_unreadable_hit_keeps_the_source_id_when_it_was_readable() -> None:
    result = read_hit(indexed_source(index_status=None))

    assert result == UnreadableRecord(DOCUMENT_ID, "docs-share", ("index_status",))


def test_an_unreadable_hit_has_no_source_id_when_it_was_not_readable() -> None:
    result = read_hit(indexed_source(source_id=None))

    assert result == UnreadableRecord(DOCUMENT_ID, None, ("source_id",))


def test_an_unreadable_record_carries_no_value() -> None:
    """読めなかった値・本文・タイトルは持たない(ログに出さない)。"""
    secret_value = {"SENTINEL": "SENTINEL-VALUE"}
    result = read_hit(
        indexed_source(index_status=secret_value, title="SENTINEL-TITLE", content="SENTINEL-BODY")
    )

    assert isinstance(result, UnreadableRecord)
    assert "SENTINEL" not in repr(result)


# --- 取得(SEP-02。S 4.2 の `index_status` と `content` の組み合わせ) ---


def read_content(source: dict[str, object], *, offset: int = 0, max_length: int = 10_000):
    return read_document_content(DOCUMENT_ID, source, offset=offset, max_length=max_length)


def test_an_indexed_document_returns_the_range_of_the_body() -> None:
    result = read_content(indexed_source(content="0123456789" * 4), offset=0, max_length=40)

    assert result == DocumentContent(
        document_id=DOCUMENT_ID,
        source_id="docs-share",
        title="経費精算の手順",
        url="https://wiki.example.com/pages/1001",
        path="規程/経費.txt",
        index_status="indexed",
        content="0123456789" * 4,
        offset=0,
        length=40,
        total_length=40,
        next_offset=None,
        truncated=False,
    )


def test_a_range_in_the_middle_has_a_next_offset() -> None:
    result = read_content(indexed_source(content="x" * 100), offset=10, max_length=20)

    assert isinstance(result, DocumentContent)
    assert (result.offset, result.length, result.total_length, result.next_offset) == (
        10,
        20,
        100,
        30,
    )


def test_the_response_offset_is_the_requested_offset_even_when_it_is_past_the_end() -> None:
    result = read_content(indexed_source(content="abc"), offset=5_000)

    assert isinstance(result, DocumentContent)
    assert (result.content, result.offset, result.length) == ("", 5_000, 0)
    assert (result.total_length, result.next_offset) == (3, None)


def test_an_empty_body_is_an_empty_content_with_a_zero_total_length() -> None:
    """`indexed` で空文字は 200・`content=""`・`total_length=0`(S 4.2)。"""
    result = read_content(indexed_source(content=""))

    assert isinstance(result, DocumentContent)
    assert (result.content, result.length, result.total_length, result.next_offset) == (
        "",
        0,
        0,
        None,
    )


def test_a_truncated_body_keeps_the_stored_flag_whatever_the_range() -> None:
    """`truncated` は索引の値(範囲外の `offset` でも変えない。SAPI-P-25)。"""
    for offset in (0, 2, 5_000):
        result = read_content(indexed_source(content="abc", truncated=True), offset=offset)

        assert isinstance(result, DocumentContent)
        assert result.truncated is True


def test_an_extract_failed_document_has_no_content_and_a_null_total_length() -> None:
    """`content=null`・`length=0`・`total_length=null`・`next_offset=null`(S 4.4)。"""
    source = without(indexed_source(index_status="extract_failed"), "content", "summary")

    result = read_content(source, offset=42)

    assert result == DocumentContent(
        document_id=DOCUMENT_ID,
        source_id="docs-share",
        title="経費精算の手順",
        url="https://wiki.example.com/pages/1001",
        path="規程/経費.txt",
        index_status="extract_failed",
        content=None,
        offset=42,
        length=0,
        total_length=None,
        next_offset=None,
        truncated=False,
    )


@pytest.mark.parametrize("content", ["a body that should not be returned", "", None, 123])
def test_an_extract_failed_document_never_returns_the_content_in_the_index(
    content: object,
) -> None:
    result = read_content(indexed_source(index_status="extract_failed", content=content))

    assert isinstance(result, DocumentContent)
    assert result.content is None
    assert result.total_length is None


@pytest.mark.parametrize("content", [None, 123, ["a"], {"a": 1}, b"bytes"])
def test_an_indexed_document_without_a_string_content_is_unreadable(content: object) -> None:
    result = read_content(indexed_source(content=content))

    assert result == UnreadableRecord(DOCUMENT_ID, "docs-share", ("content",))


def test_an_indexed_document_with_a_missing_content_key_is_unreadable() -> None:
    result = read_content(without(indexed_source(), "content"))

    assert result == UnreadableRecord(DOCUMENT_ID, "docs-share", ("content",))


def test_an_unknown_status_with_a_string_content_is_cut_like_an_indexed_one() -> None:
    result = read_content(indexed_source(index_status="archived", content="0123456789"), offset=2)

    assert isinstance(result, DocumentContent)
    assert result.index_status == "archived"  # そのまま返す
    assert (result.content, result.length, result.total_length, result.next_offset) == (
        "23456789",
        8,
        10,
        None,
    )


@pytest.mark.parametrize("missing", ["null", "missing"])
def test_an_unknown_status_without_content_has_the_shape_of_no_body(missing: str) -> None:
    source = indexed_source(index_status="archived", content=None)
    if missing == "missing":
        source = without(source, "content")

    result = read_content(source, offset=7)

    assert isinstance(result, DocumentContent)
    assert result.index_status == "archived"
    assert (result.content, result.length, result.total_length, result.next_offset) == (
        None,
        0,
        None,
        None,
    )
    assert result.offset == 7


@pytest.mark.parametrize("content", [123, ["a"], {"a": 1}])
def test_an_unknown_status_with_a_non_string_content_is_unreadable(content: object) -> None:
    result = read_content(indexed_source(index_status="archived", content=content))

    assert result == UnreadableRecord(DOCUMENT_ID, "docs-share", ("content",))


@pytest.mark.parametrize(
    ("overrides", "dropped", "expected_names"),
    [
        ({"source_id": None}, (), ("source_id",)),
        ({"source_id": 1}, (), ("source_id",)),
        ({}, ("truncated",), ("truncated",)),
        ({"truncated": None}, (), ("truncated",)),
        ({"truncated": "false"}, (), ("truncated",)),
        ({"truncated": 0}, (), ("truncated",)),
        ({"source_id": None, "truncated": None}, (), ("source_id", "truncated")),
        ({"source_id": None, "content": None}, (), ("source_id", "content")),
        (
            {"source_id": None, "truncated": None, "content": None},
            (),
            ("source_id", "truncated", "content"),
        ),
    ],
)
def test_the_unreadable_field_names_are_listed_in_the_order_of_the_response(
    overrides: dict[str, object], dropped: tuple[str, ...], expected_names: tuple[str, ...]
) -> None:
    result = read_content(without(indexed_source(**overrides), *dropped))

    assert isinstance(result, UnreadableRecord)
    assert result.field_names == expected_names


@pytest.mark.parametrize("index_status", [None, 1, ["indexed"]])
def test_an_unreadable_index_status_does_not_judge_the_content(index_status: object) -> None:
    """`index_status` が読めないと、本文を持つかどうかを判断できない(`content` は報告しない)。"""
    result = read_content(indexed_source(index_status=index_status, content=None))

    assert result == UnreadableRecord(DOCUMENT_ID, "docs-share", ("index_status",))


def test_a_missing_index_status_and_a_missing_source_id_are_both_reported() -> None:
    result = read_content(without(indexed_source(), "source_id", "index_status", "truncated"))

    assert result == UnreadableRecord(DOCUMENT_ID, None, ("source_id", "index_status", "truncated"))


def test_an_unreadable_document_carries_no_value() -> None:
    result = read_content(
        indexed_source(title="SENTINEL-TITLE", truncated="SENTINEL-FLAG", content="SENTINEL-BODY")
    )

    assert isinstance(result, UnreadableRecord)
    assert "SENTINEL" not in repr(result)


@pytest.mark.parametrize("key", ["url", "path"])
def test_a_missing_url_and_path_are_none_in_a_fetch(key: str) -> None:
    result = read_content(without(indexed_source(), key))

    assert isinstance(result, DocumentContent)
    assert getattr(result, key) is None


@pytest.mark.parametrize("key", ["url", "path"])
def test_an_empty_string_is_none_and_a_blank_string_is_kept_in_a_fetch(key: str) -> None:
    empty = read_content(indexed_source(**{key: ""}))
    blank = read_content(indexed_source(**{key: " "}))

    assert isinstance(empty, DocumentContent)
    assert getattr(empty, key) is None
    assert isinstance(blank, DocumentContent)
    assert getattr(blank, key) == " "


def test_an_empty_title_stays_empty_in_a_fetch() -> None:
    result = read_content(indexed_source(title=""))

    assert isinstance(result, DocumentContent)
    assert result.title == ""


def test_a_missing_title_is_an_empty_string_in_a_fetch() -> None:
    result = read_content(without(indexed_source(), "title"))

    assert isinstance(result, DocumentContent)
    assert result.title == ""


def test_the_slice_counts_code_points_in_a_fetch() -> None:
    content = "\N{GRINNING FACE}" * 5 + "abc"

    result = read_content(indexed_source(content=content), offset=3, max_length=4)

    assert isinstance(result, DocumentContent)
    assert result.content == "\N{GRINNING FACE}" * 2 + "ab"
    assert (result.length, result.total_length, result.next_offset) == (4, 8, 7)
