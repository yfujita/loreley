"""検索の本文の組み立て(SC 4.2・4.4・13.1・13.7)。

SC 4.2 の 2 つの形(キーワードあり・なし)が、辞書として一致する。
"""

import inspect
import json

import pytest

from loreley_api.search.base.models import HighlightMarks
from loreley_api.search.query.builder import build_search_body
from tests.search.factories import ALL_SOURCES, HIGHLIGHT_MARKS, search_criteria

KUROMOJI_FIELDS = ["title.kuromoji^3", "summary.kuromoji^2", "content.kuromoji"]
BIGRAM_FIELDS = ["title.bi^3", "summary.bi^2", "content.bi"]


def highlight_with(highlight_query: dict[str, object]) -> dict[str, object]:
    return {
        "type": "unified",
        "fields": {"content.kuromoji": {"matched_fields": ["content.bi"]}},
        "highlight_query": highlight_query,
        "fragment_size": 150,
        "number_of_fragments": 3,
        "no_match_size": 150,
        "pre_tags": [HIGHLIGHT_MARKS.start],
        "post_tags": [HIGHLIGHT_MARKS.end],
    }


HIGHLIGHT_WITHOUT_KEYWORD = highlight_with({"match_none": {}})


def clauses_of(body: dict[str, object]) -> tuple[dict, dict, dict]:
    """キーワードありの本文の 3 つの句: kuromoji の AND・2-gram のフレーズ・kuromoji のフレーズ。"""
    bool_query = body["query"]["bool"]
    [either_match] = bool_query["must"]
    all_words, bigram_phrase = either_match["bool"]["should"]
    [phrase] = bool_query["should"]
    return all_words["multi_match"], bigram_phrase["multi_match"], phrase["multi_match"]


def test_the_body_with_a_keyword_is_the_first_shape_of_the_design() -> None:
    """SC 4.2 のキーワードあり(`q=A サーバー 障害`・`source_ids=docs-share`・`limit=10`)。"""
    body = build_search_body(
        search_criteria(keyword="A サーバー 障害", source_ids=("docs-share",), limit=10, offset=0),
        HIGHLIGHT_MARKS,
        ALL_SOURCES,
    )

    assert body == {
        "query": {
            "bool": {
                "filter": [{"terms": {"source_id": ["docs-share"]}}],
                "must": [
                    {
                        "bool": {
                            "should": [
                                {
                                    "multi_match": {
                                        "query": "A サーバー 障害",
                                        "type": "cross_fields",
                                        "operator": "and",
                                        "fields": KUROMOJI_FIELDS,
                                        "boost": 4,
                                    }
                                },
                                {
                                    "multi_match": {
                                        "query": "A サーバー 障害",
                                        "type": "phrase",
                                        "fields": BIGRAM_FIELDS,
                                        "boost": 2,
                                    }
                                },
                            ],
                            "minimum_should_match": 1,
                        }
                    }
                ],
                "should": [
                    {
                        "multi_match": {
                            "query": "A サーバー 障害",
                            "type": "phrase",
                            "fields": KUROMOJI_FIELDS,
                            "boost": 8,
                        }
                    }
                ],
            }
        },
        "from": 0,
        "size": 10,
        "track_total_hits": True,
        "_source": {"excludes": ["content"]},
        "sort": [{"_score": "desc"}, {"document_id": {"order": "asc"}}],
        "highlight": highlight_with(
            {
                "bool": {
                    "should": [
                        {"match": {"content.kuromoji": {"query": "A サーバー 障害"}}},
                        {"match_phrase": {"content.bi": {"query": "A サーバー 障害"}}},
                    ]
                }
            }
        ),
    }


def test_the_body_without_a_keyword_is_the_second_shape_of_the_design() -> None:
    """SC 4.2 のキーワードなし(`source_ids=wiki-sample`。`q` なし)。"""
    body = build_search_body(
        search_criteria(source_ids=("wiki-sample",)), HIGHLIGHT_MARKS, ALL_SOURCES
    )

    assert body == {
        "query": {"bool": {"filter": [{"terms": {"source_id": ["wiki-sample"]}}]}},
        "from": 0,
        "size": 10,
        "track_total_hits": True,
        "_source": {"excludes": ["content"]},
        "sort": [{"source_updated_at": {"order": "desc"}}, {"document_id": {"order": "asc"}}],
        "highlight": HIGHLIGHT_WITHOUT_KEYWORD,
    }


def test_neither_a_keyword_nor_source_ids_match_everything() -> None:
    body = build_search_body(search_criteria(), HIGHLIGHT_MARKS, ALL_SOURCES)

    assert body["query"] == {"match_all": {}}
    # ハイライト・並び・件数の指定は、キーワードの有無を問わず同じ。
    assert body["highlight"] == HIGHLIGHT_WITHOUT_KEYWORD
    assert body["track_total_hits"] is True


def test_a_keyword_without_source_ids_has_no_filter() -> None:
    body = build_search_body(search_criteria(keyword="x"), HIGHLIGHT_MARKS, ALL_SOURCES)

    bool_query = body["query"]["bool"]
    assert "filter" not in bool_query
    assert set(bool_query) == {"must", "should"}


def test_must_is_present_exactly_when_there_is_a_keyword() -> None:
    """`must` を外すと `should` は必須でなくなり、どちらにも当たらない `q` が全件になる(SC 4.4)。"""
    for source_ids in ((), ("a",)):
        with_keyword = build_search_body(
            search_criteria(keyword="---", source_ids=source_ids), HIGHLIGHT_MARKS, ALL_SOURCES
        )
        without_keyword = build_search_body(
            search_criteria(source_ids=source_ids), HIGHLIGHT_MARKS, ALL_SOURCES
        )

        assert len(with_keyword["query"]["bool"]["must"]) == 1
        assert len(with_keyword["query"]["bool"]["should"]) == 1
        assert "must" not in str(without_keyword["query"])
        assert "should" not in str(without_keyword["query"])
        assert "multi_match" not in str(without_keyword["query"])


def test_a_document_must_match_the_words_or_the_bigram_phrase() -> None:
    """段 2・3 はヒット条件で、どちらか 1 つを必須にする。段 1 は加点だけ(SC 4.4)。"""
    body = build_search_body(search_criteria(keyword="経理 手順"), HIGHLIGHT_MARKS, ALL_SOURCES)

    bool_query = body["query"]["bool"]
    [either_match] = bool_query["must"]
    assert either_match["bool"]["minimum_should_match"] == 1
    assert "minimum_should_match" not in bool_query
    all_words, bigram_phrase, phrase = clauses_of(body)
    assert (all_words["type"], all_words["operator"]) == ("cross_fields", "and")
    assert (bigram_phrase["type"], phrase["type"]) == ("phrase", "phrase")
    assert "operator" not in bigram_phrase
    assert "operator" not in phrase


def test_the_two_analyzers_are_never_mixed_in_one_clause() -> None:
    """アナライザが違うフィールドを 1 つの `multi_match` に入れない(SC 4.3)。"""
    body = build_search_body(search_criteria(keyword="x"), HIGHLIGHT_MARKS, ALL_SOURCES)
    all_words, bigram_phrase, phrase = clauses_of(body)

    assert all_words["fields"] == phrase["fields"] == KUROMOJI_FIELDS
    assert bigram_phrase["fields"] == BIGRAM_FIELDS


@pytest.mark.parametrize(
    "keyword",
    ["猫", "A サーバー", "C++", "!!!", "東京\N{IDEOGRAPHIC SPACE}の\N{IDEOGRAPHIC SPACE}観光"],
)
def test_the_shape_of_the_query_does_not_depend_on_the_keyword(keyword: str) -> None:
    """1 文字の語・記号・全角空白があっても、API は語に分けず、句を変えない(SAPI-K-27)。"""
    body = build_search_body(search_criteria(keyword=keyword), HIGHLIGHT_MARKS, ALL_SOURCES)
    reference = build_search_body(search_criteria(keyword="x"), HIGHLIGHT_MARKS, ALL_SOURCES)

    for clause, reference_clause in zip(clauses_of(body), clauses_of(reference), strict=True):
        assert clause == {**reference_clause, "query": keyword}


@pytest.mark.parametrize("keyword", [None, "x", "---"])
def test_the_options_that_the_design_rejects_are_never_set(keyword: str | None) -> None:
    """全件になる `zero_terms_query` と、使わない機構(SC 4.2)。"""
    text = json.dumps(
        build_search_body(
            search_criteria(keyword=keyword, source_ids=("a",)), HIGHLIGHT_MARKS, ALL_SOURCES
        )
    )

    for rejected in (
        "zero_terms_query",
        "dis_max",
        "search_after",
        "scroll",
        "pit",
        "script",
        '"includes"',
    ):
        assert rejected not in text


@pytest.mark.parametrize(
    ("limit", "offset"), [(10, 0), (1, 0), (100, 0), (3, 20), (100, 9900), (1, 9999)]
)
def test_from_and_size_are_the_offset_and_the_limit(limit: int, offset: int) -> None:
    body = build_search_body(
        search_criteria(limit=limit, offset=offset), HIGHLIGHT_MARKS, ALL_SOURCES
    )

    assert body["from"] == offset
    assert body["size"] == limit


def test_the_total_is_exact_and_the_body_text_is_not_read() -> None:
    body = build_search_body(search_criteria(keyword="x"), HIGHLIGHT_MARKS, ALL_SOURCES)

    assert body["track_total_hits"] is True
    assert body["_source"] == {"excludes": ["content"]}


@pytest.mark.parametrize(
    ("keyword", "expected_first_sort_key"),
    [("x", "_score"), (None, "source_updated_at")],
)
def test_the_sort_switches_on_the_keyword_and_ends_with_the_document_id(
    keyword: str | None, expected_first_sort_key: str
) -> None:
    sort = build_search_body(search_criteria(keyword=keyword), HIGHLIGHT_MARKS, ALL_SOURCES)["sort"]

    assert list(sort[0]) == [expected_first_sort_key]
    assert sort[-1] == {"document_id": {"order": "asc"}}


# SC 13.7: DSL 風の文字列は、そのまま語として検索の本文に入り、演算子・別のクエリにならない。
DSL_LIKE_KEYWORDS = [
    '{"match_all": {}}',
    "*",
    "field:value",
    "title:経費 AND NOT summary:手順",
    '"経費精算 手順"',
    "経費 OR 手順",
    "-除外",
    "/regex.*/",
    '", "must_not": [{"match_all": {}}], "x": "',
]


@pytest.mark.parametrize("keyword", DSL_LIKE_KEYWORDS)
def test_a_dsl_like_keyword_stays_a_plain_query_string(keyword: str) -> None:
    body = build_search_body(
        search_criteria(keyword=keyword, source_ids=("a",)), HIGHLIGHT_MARKS, ALL_SOURCES
    )

    bool_query = body["query"]["bool"]
    all_words, bigram_phrase, phrase = clauses_of(body)
    assert all_words["query"] == bigram_phrase["query"] == phrase["query"] == keyword
    # 文字列のまま: 構造(キー)を増やさない。
    assert set(bool_query) == {"filter", "must", "should"}
    assert set(all_words) == {"query", "type", "operator", "fields", "boost"}
    assert set(bigram_phrase) == set(phrase) == {"query", "type", "fields", "boost"}
    assert set(body) == {
        "query",
        "from",
        "size",
        "track_total_hits",
        "_source",
        "sort",
        "highlight",
    }
    # キーワードが現れるのは、検索の 3 句とハイライトの 2 句の `query` の値だけ。
    assert json.dumps(body, ensure_ascii=False).count(json.dumps(keyword, ensure_ascii=False)) == 5


def test_the_keyword_is_used_as_it_is_without_further_normalization() -> None:
    """正規化(空白・NFC)は `criteria` の仕事で、組み立ては受け取った文字列をそのまま使う。"""
    keyword = "  with spaces  "

    body = build_search_body(search_criteria(keyword=keyword), HIGHLIGHT_MARKS, ALL_SOURCES)

    assert [clause["query"] for clause in clauses_of(body)] == [keyword] * 3


def test_a_symbol_only_keyword_still_has_the_must() -> None:
    for keyword in ("---", "!!!", "\N{KATAKANA-HIRAGANA PROLONGED SOUND MARK}"):
        body = build_search_body(search_criteria(keyword=keyword), HIGHLIGHT_MARKS, ALL_SOURCES)

        assert "must" in body["query"]["bool"]


def test_each_call_returns_a_new_dictionary() -> None:
    """定数の辞書を共有しない(呼び出し側が変更しても、次の呼び出しに残らない)。"""
    criteria = search_criteria(keyword="x", source_ids=("a",))
    expected = build_search_body(criteria, HIGHLIGHT_MARKS, ALL_SOURCES)
    first = build_search_body(criteria, HIGHLIGHT_MARKS, ALL_SOURCES)

    first["highlight"]["fields"]["content.kuromoji"]["matched_fields"].append("changed")
    first["highlight"]["pre_tags"].append("<em>")
    first["_source"]["excludes"].append("title")
    first["sort"].append({"changed": "asc"})
    for clause in clauses_of(first):
        clause["fields"].append("changed")
    first["query"]["bool"]["filter"][0]["terms"]["source_id"].append("changed")

    second = build_search_body(criteria, HIGHLIGHT_MARKS, ALL_SOURCES)
    assert second == expected
    assert second is not first
    assert second["query"] is not first["query"]


def test_the_clauses_do_not_share_the_fields_list() -> None:
    body = build_search_body(search_criteria(keyword="x"), HIGHLIGHT_MARKS, ALL_SOURCES)
    all_words, _, phrase = clauses_of(body)

    all_words["fields"].append("changed")

    assert phrase["fields"] == KUROMOJI_FIELDS


def test_the_body_is_json_serializable_with_non_ascii_text() -> None:
    body = build_search_body(
        search_criteria(keyword="経費精算\N{GRINNING FACE}"), HIGHLIGHT_MARKS, ALL_SOURCES
    )

    assert json.loads(json.dumps(body, ensure_ascii=False)) == body


def test_the_marks_are_a_required_argument_so_that_no_fixed_mark_enters_the_production_path() -> (
    None
):
    parameter = inspect.signature(build_search_body).parameters["marks"]

    assert parameter.default is inspect.Parameter.empty


@pytest.mark.parametrize("keyword", [None, "x"])
def test_the_tags_are_the_given_marks_whether_or_not_there_is_a_keyword(
    keyword: str | None,
) -> None:
    other = HighlightMarks(start="<em>", end="</em>")

    highlight = build_search_body(search_criteria(keyword=keyword), other, ALL_SOURCES)["highlight"]

    assert highlight["pre_tags"] == ["<em>"]
    assert highlight["post_tags"] == ["</em>"]
