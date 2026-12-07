"""検索フィールドの表と `_source` の絞り込み(SC 3.3・4.3・4.9)。"""

from loreley_api.search.base.constants import MAX_KEYWORD_LENGTH
from loreley_api.search.query.fields import (
    FETCH_SOURCE_INCLUDES,
    SEARCH_FIELDS,
    SEARCH_SOURCE_EXCLUDES,
    SearchField,
    boosted_field_names,
)

# OpenSearch の `indices.query.bool.max_clause_count` の既定。許可リスト外で実行時には読めない。
MAX_CLAUSE_COUNT = 1_024


def test_the_fields_and_the_weights_are_the_ones_of_the_design() -> None:
    assert list(SEARCH_FIELDS) == [
        SearchField("title", 3),
        SearchField("summary", 2),
        SearchField("content", 1),
    ]


def test_the_boosted_names_omit_the_weight_of_one() -> None:
    assert boosted_field_names() == ["title^3", "summary^2", "content"]


def test_the_boosted_names_are_a_new_list_every_time() -> None:
    names = boosted_field_names()
    names.append("changed")

    assert boosted_field_names() == ["title^3", "summary^2", "content"]


def test_the_field_table_keeps_room_under_the_max_clause_count() -> None:
    """`len(SEARCH_FIELDS) * 256 + 1 < 1,024`(SC 4.9)。フィールドを足すとここで落ちる。

    節の数は「語数 * フィールド数」にほぼ比例する。実測では、3 フィールドで異なる文字が
    341〜342 字を超えると 400 になった。フィールドを足す・アナライザを変えるときは、`q` の
    最大長を再検証する(S 2.7)。
    """
    assert len(SEARCH_FIELDS) * MAX_KEYWORD_LENGTH + 1 < MAX_CLAUSE_COUNT


def test_one_more_field_would_break_the_static_check() -> None:
    """検査が空振りしていない: 4 フィールドで 256 字は 1,025 になり、上限(1,024)に達する。"""
    assert (len(SEARCH_FIELDS) + 1) * MAX_KEYWORD_LENGTH + 1 >= MAX_CLAUSE_COUNT


def test_the_listing_does_not_read_the_body_text() -> None:
    assert SEARCH_SOURCE_EXCLUDES == ("content",)


def test_the_fetch_reads_exactly_the_fields_of_the_response() -> None:
    assert FETCH_SOURCE_INCLUDES == (
        "source_id",
        "title",
        "url",
        "path",
        "index_status",
        "content",
        "truncated",
    )
