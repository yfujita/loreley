"""SEP-02 の取得条件(S 4.1・4.5)。違反はすべて集め、S 2.4 の並びにする(SAM-U-1)。"""

import itertools

import pytest

from loreley_api.search.base.errors import InvalidCriteriaError
from loreley_api.search.base.models import FetchCriteria
from loreley_api.search.criteria.fetch import read_fetch_criteria
from loreley_api.search.criteria.integers import parse_integer_notation

DOCUMENT_ID = "0123456789abcdef" * 4


def read(
    *,
    document_id: str = DOCUMENT_ID,
    offset: str | None = None,
    max_length: str | None = None,
    unknown_fields: tuple[str, ...] = (),
) -> FetchCriteria:
    """ルーターと同じく、整数は文字列の表記から読む(`None` は未指定)。"""
    return read_fetch_criteria(
        document_id=document_id,
        offset=None if offset is None else parse_integer_notation(offset),
        max_length=None if max_length is None else parse_integer_notation(max_length),
        unknown_fields=unknown_fields,
    )


def violations_of(**kwargs: object) -> list[tuple[str, str]]:
    with pytest.raises(InvalidCriteriaError) as raised:
        read(**kwargs)
    return [(v.field, v.reason.value) for v in raised.value.violations]


# --- 正常 ---


def test_everything_omitted_is_the_first_ten_thousand_code_points() -> None:
    assert read() == FetchCriteria(document_id=DOCUMENT_ID, offset=0, max_length=10_000)


def test_valid_values_are_kept() -> None:
    assert read(offset="40", max_length="100000") == FetchCriteria(
        document_id=DOCUMENT_ID, offset=40, max_length=100_000
    )


@pytest.mark.parametrize("max_length", ["1", "10000", "100000", "0100"])
def test_the_boundaries_of_max_length_are_accepted(max_length: str) -> None:
    assert read(max_length=max_length).max_length == int(max_length)


@pytest.mark.parametrize("offset", ["0", "1747614", "9223372036854775807"])
def test_an_offset_is_not_compared_with_the_length_of_the_body(offset: str) -> None:
    """本文の長さを超える `offset` は範囲外ではなく、空の本文になる(S 4.3)。上限は int64。"""
    assert read(offset=offset).offset == int(offset)


# --- S 4.5 の対応表の全行 ---


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({"document_id": "ABC"}, [("document_id", "format")]),
        ({"document_id": ""}, [("document_id", "format")]),
        ({"document_id": "A" * 64}, [("document_id", "format")]),  # 大文字は違反(404 にしない)
        ({"document_id": "a" * 63}, [("document_id", "format")]),
        ({"document_id": "a" * 65}, [("document_id", "format")]),
        ({"document_id": "g" * 64}, [("document_id", "format")]),
        ({"document_id": DOCUMENT_ID + "\n"}, [("document_id", "format")]),
        ({"unknown_fields": ("sort",)}, [("sort", "unknown_field")]),
        ({"offset": "abc"}, [("offset", "type")]),
        ({"offset": ""}, [("offset", "type")]),
        ({"offset": "1.5"}, [("offset", "type")]),
        ({"offset": "-1"}, [("offset", "range")]),
        ({"offset": "99999999999999999999"}, [("offset", "range")]),
        ({"offset": "9223372036854775808"}, [("offset", "range")]),
        ({"offset": "9" * 5000}, [("offset", "range")]),
        ({"max_length": "abc"}, [("max_length", "type")]),
        ({"max_length": ""}, [("max_length", "type")]),
        ({"max_length": "0"}, [("max_length", "range")]),
        ({"max_length": "-1"}, [("max_length", "range")]),
        ({"max_length": "100001"}, [("max_length", "range")]),
        ({"max_length": "9" * 5000}, [("max_length", "range")]),
    ],
)
def test_each_row_of_the_input_table_is_a_violation(
    kwargs: dict[str, object], expected: list[tuple[str, str]]
) -> None:
    assert violations_of(**kwargs) == expected


# --- 違反の並び(S 2.4。S 4.6 の例 5) ---


def test_the_example_of_the_design_document_lists_both_ranges() -> None:
    """`?offset=-1&max_length=0`(S 4.6 例 5)。"""
    assert violations_of(offset="-1", max_length="0") == [
        ("offset", "range"),
        ("max_length", "range"),
    ]


def test_all_violations_come_in_the_order_of_the_table() -> None:
    assert violations_of(
        document_id="ABC",
        unknown_fields=("zeta", "sort"),
        offset="x",
        max_length="0",
    ) == [
        ("document_id", "format"),
        ("zeta", "unknown_field"),
        ("sort", "unknown_field"),
        ("offset", "type"),
        ("max_length", "range"),
    ]


def test_a_query_parameter_named_document_id_is_unknown_and_not_a_path_violation() -> None:
    assert violations_of(unknown_fields=("document_id",), document_id="short") == [
        ("document_id", "format"),
        ("document_id", "unknown_field"),
    ]


def test_type_and_range_never_appear_together_for_the_same_parameter() -> None:
    inputs = (None, "1", "abc", "", "0", "-1", "100001", "9" * 30, "+1", "1e3")
    checked = 0
    for offset, max_length in itertools.product(inputs, inputs):
        try:
            read(offset=offset, max_length=max_length)
        except InvalidCriteriaError as error:
            violations = [(v.field, v.reason.value) for v in error.violations]
        else:
            continue
        checked += 1

        assert len(violations) == len(set(violations))
        for field in ("offset", "max_length"):
            reasons = {reason for name, reason in violations if name == field}
            assert len(reasons) <= 1, (field, offset, max_length)
    assert checked > 50  # 空振りしていない


def test_the_error_does_not_contain_the_document_id() -> None:
    secret = "SENTINEL-DOCUMENT-ID"
    with pytest.raises(InvalidCriteriaError) as raised:
        read(document_id=secret)

    assert secret not in f"{raised.value!s} {raised.value!r} {raised.value.violations!r}"
