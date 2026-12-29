"""フィルタ句(SC 4.7。認証・認可の設計書 12.1)。"""

import pytest

from loreley_api.common.access import SelectedSources
from loreley_api.search.query.filters import FILTER_BUILDERS, build_filters, source_ids_filter
from tests.search.factories import ALL_SOURCES, search_criteria


def test_no_source_ids_make_no_filter() -> None:
    criteria = search_criteria()

    assert source_ids_filter(criteria, ALL_SOURCES) is None
    assert build_filters(criteria, ALL_SOURCES) == []


def test_source_ids_make_a_terms_filter_on_the_keyword_field() -> None:
    criteria = search_criteria(source_ids=("docs-share", "wiki"))

    assert build_filters(criteria, ALL_SOURCES) == [
        {"terms": {"source_id": ["docs-share", "wiki"]}}
    ]


def test_a_nonexistent_id_is_not_an_error_so_it_is_passed_as_it_is() -> None:
    criteria = search_criteria(source_ids=("no-such-source",))

    assert build_filters(criteria, ALL_SOURCES) == [{"terms": {"source_id": ["no-such-source"]}}]


def test_the_filter_does_not_depend_on_the_keyword() -> None:
    with_keyword = search_criteria(keyword="x", source_ids=("a",))
    without_keyword = search_criteria(source_ids=("a",))

    assert build_filters(with_keyword, ALL_SOURCES) == build_filters(without_keyword, ALL_SOURCES)


def test_the_filter_is_a_new_list_every_time() -> None:
    criteria = search_criteria(source_ids=("a",))
    first = build_filters(criteria, ALL_SOURCES)
    first[0]["terms"]["source_id"].append("changed")

    assert build_filters(criteria, ALL_SOURCES) == [{"terms": {"source_id": ["a"]}}]


def test_the_extension_point_is_a_tuple_of_functions() -> None:
    assert list(FILTER_BUILDERS) == [source_ids_filter]


@pytest.mark.parametrize(
    ("allowed", "requested", "expected"),
    [
        pytest.param({"b", "a"}, (), ["a", "b"], id="no-request"),
        pytest.param({"a", "b"}, ("b", "c"), ["b"], id="intersection"),
        pytest.param({"a"}, ("a", "a"), ["a"], id="repeated-request"),
        pytest.param({"a"}, ("c",), [], id="nothing-allowed"),
        pytest.param(set(), (), [], id="no-permission"),
        pytest.param(set(), ("a",), [], id="no-permission-with-request"),
    ],
)
def test_a_selected_access_always_makes_a_filter_within_the_allowed_sources(
    allowed: set[str], requested: tuple[str, ...], expected: list[str]
) -> None:
    access = SelectedSources(frozenset(allowed))

    filters = build_filters(search_criteria(source_ids=requested), access)

    assert filters == [{"terms": {"source_id": expected}}]
