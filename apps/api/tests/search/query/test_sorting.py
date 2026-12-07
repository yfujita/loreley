"""並び順(S 3.3。SC 4.8)。"""

from loreley_api.search.query.sorting import sort_of
from tests.search.factories import search_criteria

DOCUMENT_ID_ASCENDING = {"document_id": {"order": "asc"}}


def test_a_keyword_sorts_by_score_descending_then_document_id() -> None:
    assert sort_of(search_criteria(keyword="経費精算")) == [
        {"_score": "desc"},
        DOCUMENT_ID_ASCENDING,
    ]


def test_no_keyword_sorts_by_source_updated_at_descending_then_document_id() -> None:
    assert sort_of(search_criteria()) == [
        {"source_updated_at": {"order": "desc"}},
        DOCUMENT_ID_ASCENDING,
    ]


def test_the_last_key_is_always_the_document_id_so_that_ties_are_fixed() -> None:
    for criteria in (
        search_criteria(),
        search_criteria(keyword="x"),
        search_criteria(source_ids=("a",)),
        search_criteria(keyword="x", source_ids=("a",), limit=100, offset=50),
    ):
        assert sort_of(criteria)[-1] == DOCUMENT_ID_ASCENDING


def test_the_order_does_not_depend_on_the_filter_or_the_window() -> None:
    assert sort_of(search_criteria(source_ids=("a",), limit=1, offset=9)) == sort_of(
        search_criteria()
    )


def test_a_symbol_only_keyword_is_still_a_keyword_so_the_score_decides() -> None:
    """記号のみの `q` もキーワードとして扱う(API は語数を判定しない。SAPI-P-35)。"""
    assert sort_of(search_criteria(keyword="---"))[0] == {"_score": "desc"}


def test_the_sort_is_a_new_list_every_time() -> None:
    criteria = search_criteria()
    sort_of(criteria).append({"changed": "asc"})
    sort_of(criteria)[0]["source_updated_at"]["order"] = "asc"

    assert sort_of(criteria) == [
        {"source_updated_at": {"order": "desc"}},
        DOCUMENT_ID_ASCENDING,
    ]
