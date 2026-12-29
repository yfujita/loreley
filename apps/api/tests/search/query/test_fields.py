"""検索フィールドと段の表、`_source` の絞り込み、節の数の前提(SC 3.3・4.3・4.9)。"""

from loreley_api.search.query.builder import build_search_body
from loreley_api.search.query.fields import (
    BIGRAM,
    BIGRAM_PHRASE,
    FETCH_SOURCE_INCLUDES,
    KUROMOJI,
    KUROMOJI_ALL_WORDS,
    KUROMOJI_PHRASE,
    SEARCH_FIELDS,
    SEARCH_SOURCE_EXCLUDES,
    SearchField,
    SearchStage,
    boosted_field_names,
)
from tests.search.factories import ALL_SOURCES, HIGHLIGHT_MARKS, search_criteria


def test_the_fields_and_the_weights_are_the_ones_of_the_design() -> None:
    assert list(SEARCH_FIELDS) == [
        SearchField("title", 3),
        SearchField("summary", 2),
        SearchField("content", 1),
    ]


def test_the_stages_are_the_ones_of_the_design() -> None:
    assert (
        SearchStage("kuromoji", "phrase", 8),
        SearchStage("kuromoji", "cross_fields", 4, "and"),
        SearchStage("bi", "phrase", 2),
    ) == (KUROMOJI_PHRASE, KUROMOJI_ALL_WORDS, BIGRAM_PHRASE)


def test_the_stages_are_boosted_in_the_order_of_the_design() -> None:
    assert KUROMOJI_PHRASE.boost > KUROMOJI_ALL_WORDS.boost > BIGRAM_PHRASE.boost


def test_the_boosted_names_are_sub_fields_and_omit_the_weight_of_one() -> None:
    assert boosted_field_names(KUROMOJI) == [
        "title.kuromoji^3",
        "summary.kuromoji^2",
        "content.kuromoji",
    ]
    assert boosted_field_names(BIGRAM) == ["title.bi^3", "summary.bi^2", "content.bi"]


def test_the_boosted_names_are_a_new_list_every_time() -> None:
    names = boosted_field_names(BIGRAM)
    names.append("changed")

    assert boosted_field_names(BIGRAM) == ["title.bi^3", "summary.bi^2", "content.bi"]


def test_the_clauses_that_grow_with_the_keyword_are_the_ones_that_were_measured() -> None:
    """節の数(`indices.query.bool.max_clause_count`。既定 1,024)の前提を固定する(SC 4.9)。

    上限は実行時に読めず、節の数はアナライザの出力(NFKC の展開・語の分割・2-gram の数)で
    決まるので、式では検査できない。この構造で `q` が 100 コードポイント以下なら、当たる文書を
    置いた 2,041 通りの入力のうち `\N{ARABIC LIGATURE SALLALLAHOU ALAYHE WASALLAM}` x 100 の
    1 通りだけが超える(本タスクの作業記録 0019 の実測。既知の制限)。段・フィールド・アナライザを
    変えてこのテストが落ちたら、最大長の入力(SC 13.3)を当たる文書を置いた実機にハイライトつきで
    送って測り直す。
    """
    body = build_search_body(search_criteria(keyword="x"), HIGHLIGHT_MARKS, ALL_SOURCES)
    bool_query = body["query"]["bool"]
    [either_match] = bool_query["must"]

    clauses = [*either_match["bool"]["should"], *bool_query["should"]]
    shapes = [
        (clause["multi_match"]["type"], len(clause["multi_match"]["fields"])) for clause in clauses
    ]

    assert sorted(shapes) == [("cross_fields", 3), ("phrase", 3), ("phrase", 3)]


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
