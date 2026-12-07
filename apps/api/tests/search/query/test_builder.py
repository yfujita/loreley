"""検索の本文の組み立て(SC 4.2・4.4・13.1・13.7)。

SC 4.2 の 2 つの形(キーワードあり・なし)が、辞書として一致する。
"""

import inspect
import json

import pytest

from loreley_api.search.base.models import HighlightMarks
from loreley_api.search.query.builder import build_search_body
from tests.search.factories import HIGHLIGHT_MARKS, search_criteria

HIGHLIGHT = {
    "type": "unified",
    "fields": {"content": {}},
    "fragment_size": 150,
    "number_of_fragments": 3,
    "no_match_size": 150,
    "pre_tags": [HIGHLIGHT_MARKS.start],
    "post_tags": [HIGHLIGHT_MARKS.end],
}
FIELDS = ["title^3", "summary^2", "content"]


def test_the_body_with_a_keyword_is_the_first_shape_of_the_design() -> None:
    """SC 4.2 のキーワードあり(`q=経費精算 手順`・`source_ids=docs-share`・`limit=10`)。"""
    body = build_search_body(
        search_criteria(keyword="経費精算 手順", source_ids=("docs-share",), limit=10, offset=0),
        HIGHLIGHT_MARKS,
    )

    assert body == {
        "query": {
            "bool": {
                "filter": [{"terms": {"source_id": ["docs-share"]}}],
                "must": [
                    {
                        "multi_match": {
                            "query": "経費精算 手順",
                            "type": "cross_fields",
                            "operator": "and",
                            "fields": FIELDS,
                        }
                    }
                ],
                "should": [
                    {
                        "multi_match": {
                            "query": "経費精算 手順",
                            "type": "phrase",
                            "fields": FIELDS,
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
        "highlight": HIGHLIGHT,
    }


def test_the_body_without_a_keyword_is_the_second_shape_of_the_design() -> None:
    """SC 4.2 のキーワードなし(`source_ids=wiki-sample`。`q` なし)。"""
    body = build_search_body(search_criteria(source_ids=("wiki-sample",)), HIGHLIGHT_MARKS)

    assert body == {
        "query": {"bool": {"filter": [{"terms": {"source_id": ["wiki-sample"]}}]}},
        "from": 0,
        "size": 10,
        "track_total_hits": True,
        "_source": {"excludes": ["content"]},
        "sort": [{"source_updated_at": {"order": "desc"}}, {"document_id": {"order": "asc"}}],
        "highlight": HIGHLIGHT,
    }


def test_neither_a_keyword_nor_source_ids_match_everything() -> None:
    body = build_search_body(search_criteria(), HIGHLIGHT_MARKS)

    assert body["query"] == {"match_all": {}}
    # ハイライト・並び・件数の指定は、キーワードの有無を問わず同じ。
    assert body["highlight"] == HIGHLIGHT
    assert body["track_total_hits"] is True


def test_a_keyword_without_source_ids_has_no_filter() -> None:
    body = build_search_body(search_criteria(keyword="x"), HIGHLIGHT_MARKS)

    bool_query = body["query"]["bool"]
    assert "filter" not in bool_query
    assert set(bool_query) == {"must", "should"}


def test_must_is_present_exactly_when_there_is_a_keyword() -> None:
    """`must` を外すと、`should` は必須でなくなり、記号のみの `q` が全件になる(SC 4.4)。"""
    for source_ids in ((), ("a",)):
        with_keyword = build_search_body(
            search_criteria(keyword="---", source_ids=source_ids), HIGHLIGHT_MARKS
        )
        without_keyword = build_search_body(search_criteria(source_ids=source_ids), HIGHLIGHT_MARKS)

        assert len(with_keyword["query"]["bool"]["must"]) == 1
        assert len(with_keyword["query"]["bool"]["should"]) == 1
        assert "must" not in str(without_keyword["query"])
        assert "should" not in str(without_keyword["query"])
        assert "multi_match" not in str(without_keyword["query"])


def test_the_must_requires_all_the_words_across_the_fields() -> None:
    body = build_search_body(search_criteria(keyword="経理 手順"), HIGHLIGHT_MARKS)

    [must] = body["query"]["bool"]["must"]
    assert must["multi_match"]["type"] == "cross_fields"
    assert must["multi_match"]["operator"] == "and"


def test_the_should_adds_a_score_for_the_same_phrase_without_requiring_it() -> None:
    body = build_search_body(search_criteria(keyword="東京都"), HIGHLIGHT_MARKS)

    [should] = body["query"]["bool"]["should"]
    assert should["multi_match"]["type"] == "phrase"
    assert "operator" not in should["multi_match"]
    assert "minimum_should_match" not in body["query"]["bool"]


def test_must_and_should_use_the_same_field_table() -> None:
    body = build_search_body(search_criteria(keyword="x"), HIGHLIGHT_MARKS)

    [must] = body["query"]["bool"]["must"]
    [should] = body["query"]["bool"]["should"]
    assert must["multi_match"]["fields"] == should["multi_match"]["fields"] == FIELDS


@pytest.mark.parametrize("keyword", [None, "x", "---"])
def test_the_options_that_the_design_rejects_are_never_set(keyword: str | None) -> None:
    """全件になる `zero_terms_query`、逆効果の `highlight_query`、使わない機構(SC 4.2)。"""
    text = json.dumps(
        build_search_body(search_criteria(keyword=keyword, source_ids=("a",)), HIGHLIGHT_MARKS)
    )

    for rejected in (
        "zero_terms_query",
        "highlight_query",
        "minimum_should_match",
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
    body = build_search_body(search_criteria(limit=limit, offset=offset), HIGHLIGHT_MARKS)

    assert body["from"] == offset
    assert body["size"] == limit


def test_the_total_is_exact_and_the_body_text_is_not_read() -> None:
    body = build_search_body(search_criteria(keyword="x"), HIGHLIGHT_MARKS)

    assert body["track_total_hits"] is True
    assert body["_source"] == {"excludes": ["content"]}


@pytest.mark.parametrize(
    ("keyword", "expected_first_sort_key"),
    [("x", "_score"), (None, "source_updated_at")],
)
def test_the_sort_switches_on_the_keyword_and_ends_with_the_document_id(
    keyword: str | None, expected_first_sort_key: str
) -> None:
    sort = build_search_body(search_criteria(keyword=keyword), HIGHLIGHT_MARKS)["sort"]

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
def test_a_dsl_like_keyword_stays_a_plain_query_string_of_the_multi_match(keyword: str) -> None:
    body = build_search_body(search_criteria(keyword=keyword, source_ids=("a",)), HIGHLIGHT_MARKS)

    bool_query = body["query"]["bool"]
    [must] = bool_query["must"]
    [should] = bool_query["should"]
    assert must["multi_match"]["query"] == keyword
    assert should["multi_match"]["query"] == keyword
    # 文字列のまま: 構造(キー)を増やさない。
    assert set(bool_query) == {"filter", "must", "should"}
    assert set(must["multi_match"]) == {"query", "type", "operator", "fields"}
    assert set(should["multi_match"]) == {"query", "type", "fields"}
    assert set(body) == {
        "query",
        "from",
        "size",
        "track_total_hits",
        "_source",
        "sort",
        "highlight",
    }
    # キーワードが現れるのは、2 つの `query` の値だけ。
    assert json.dumps(body, ensure_ascii=False).count(json.dumps(keyword, ensure_ascii=False)) == 2


def test_the_keyword_is_used_as_it_is_without_further_normalization() -> None:
    """正規化(空白・NFC)は `criteria` の仕事で、組み立ては受け取った文字列をそのまま使う。"""
    keyword = "  with spaces  "

    body = build_search_body(search_criteria(keyword=keyword), HIGHLIGHT_MARKS)

    assert body["query"]["bool"]["must"][0]["multi_match"]["query"] == keyword


def test_a_symbol_only_keyword_still_has_the_must() -> None:
    for keyword in ("---", "!!!", "\N{KATAKANA-HIRAGANA PROLONGED SOUND MARK}"):
        body = build_search_body(search_criteria(keyword=keyword), HIGHLIGHT_MARKS)

        assert "must" in body["query"]["bool"]


def test_each_call_returns_a_new_dictionary() -> None:
    """定数の辞書を共有しない(呼び出し側が変更しても、次の呼び出しに残らない)。"""
    criteria = search_criteria(keyword="x", source_ids=("a",))
    first = build_search_body(criteria, HIGHLIGHT_MARKS)

    first["highlight"]["fields"]["content"]["changed"] = True
    first["highlight"]["pre_tags"].append("<em>")
    first["_source"]["excludes"].append("title")
    first["sort"].append({"changed": "asc"})
    first["query"]["bool"]["must"][0]["multi_match"]["fields"].append("changed")
    first["query"]["bool"]["filter"][0]["terms"]["source_id"].append("changed")

    second = build_search_body(criteria, HIGHLIGHT_MARKS)
    assert second == build_search_body(criteria, HIGHLIGHT_MARKS)
    assert second["highlight"] == HIGHLIGHT
    assert second["_source"] == {"excludes": ["content"]}
    assert second["query"]["bool"]["must"][0]["multi_match"]["fields"] == FIELDS
    assert second["query"]["bool"]["filter"] == [{"terms": {"source_id": ["a"]}}]
    assert second is not first
    assert second["query"] is not first["query"]


def test_the_must_and_the_should_do_not_share_the_fields_list() -> None:
    body = build_search_body(search_criteria(keyword="x"), HIGHLIGHT_MARKS)
    bool_query = body["query"]["bool"]

    bool_query["must"][0]["multi_match"]["fields"].append("changed")

    assert bool_query["should"][0]["multi_match"]["fields"] == FIELDS


def test_the_body_is_json_serializable_with_non_ascii_text() -> None:
    body = build_search_body(search_criteria(keyword="経費精算\N{GRINNING FACE}"), HIGHLIGHT_MARKS)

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

    highlight = build_search_body(search_criteria(keyword=keyword), other)["highlight"]

    assert highlight["pre_tags"] == ["<em>"]
    assert highlight["post_tags"] == ["</em>"]
