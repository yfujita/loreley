"""ハイライトの設定(SC 5.2・5.3・13.1)。"""

import pytest

from loreley_api.search.base.models import HighlightMarks
from loreley_api.search.query.highlight import (
    HIGHLIGHT_FRAGMENT_SIZE,
    HIGHLIGHT_NO_MATCH_SIZE,
    HIGHLIGHT_NUMBER_OF_FRAGMENTS,
    highlight_settings,
)

MARKS = HighlightMarks(start="\ue0000123456789abcdef", end="\ue0010123456789abcdef")


def expected_settings(highlight_query: dict[str, object]) -> dict[str, object]:
    return {
        "type": "unified",
        "fields": {"content.kuromoji": {"matched_fields": ["content.bi"]}},
        "highlight_query": highlight_query,
        "fragment_size": 150,
        "number_of_fragments": 3,
        "no_match_size": 150,
        "pre_tags": [MARKS.start],
        "post_tags": [MARKS.end],
    }


def highlight_query_of(keyword: str) -> dict[str, object]:
    return {
        "bool": {
            "should": [
                {"match": {"content.kuromoji": {"query": keyword}}},
                {"match_phrase": {"content.bi": {"query": keyword}}},
            ]
        }
    }


def test_the_settings_with_a_keyword_are_the_ones_of_the_design() -> None:
    assert highlight_settings("A サーバー 障害", MARKS) == expected_settings(
        highlight_query_of("A サーバー 障害")
    )


def test_the_settings_without_a_keyword_highlight_nothing() -> None:
    """本文の先頭(`no_match_size`)だけが要る(SC 5.3)。"""
    assert highlight_settings(None, MARKS) == expected_settings({"match_none": {}})


@pytest.mark.parametrize(
    "keyword",
    [
        "猫",
        "A\N{IDEOGRAPHIC SPACE}サーバー",
        "C++ !!!",
        "---",
        "東京 の 観光",
    ],
)
def test_the_highlight_query_keeps_the_whole_keyword_in_two_clauses(keyword: str) -> None:
    """API は語に分けない(空白・1 文字の語・記号があっても 2 句のまま。SAPI-K-27)。"""
    assert highlight_settings(keyword, MARKS)["highlight_query"] == highlight_query_of(keyword)


def test_the_numbers_match_the_provisional_values_of_the_contract_table() -> None:
    """S 2.7: `fragment_size` / `number_of_fragments` / `no_match_size` = 150 / 3 / 150。"""
    assert (HIGHLIGHT_FRAGMENT_SIZE, HIGHLIGHT_NUMBER_OF_FRAGMENTS, HIGHLIGHT_NO_MATCH_SIZE) == (
        150,
        3,
        150,
    )


def test_the_tags_are_the_given_marks_themselves() -> None:
    """目印は要求ごとに作って渡す。設定は形を知らず、受けた文字列をそのまま入れる(SC 5.2)。"""
    other = HighlightMarks(start="<em>", end="</em>")

    settings = highlight_settings("x", other)

    assert settings["pre_tags"] == ["<em>"]
    assert settings["post_tags"] == ["</em>"]


@pytest.mark.parametrize("keyword", [None, "x"])
def test_the_options_that_the_design_rejects_are_not_set(keyword: str | None) -> None:
    """`encoder: html` は二重エンコード、plain は大きな本文で 400。"""
    settings = highlight_settings(keyword, MARKS)

    assert settings["type"] == "unified"
    for rejected in ("encoder", "boundary_scanner", "fragmenter"):
        assert rejected not in settings


def test_the_settings_are_a_new_dictionary_every_time() -> None:
    settings = highlight_settings("x", MARKS)
    settings["fields"]["content.kuromoji"]["matched_fields"].append("changed")
    settings["highlight_query"]["bool"]["should"].append("changed")
    settings["pre_tags"].append("<em>")

    assert highlight_settings("x", MARKS) == expected_settings(highlight_query_of("x"))
