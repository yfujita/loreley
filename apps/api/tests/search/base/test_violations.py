"""入力の違反の並び(S 2.4。SAM-U-1)。"""

import pytest

from loreley_api.search.base.violations import (
    FieldViolation,
    Reason,
    ViolationOrder,
    order_violations,
)

SEARCH_ORDER = ViolationOrder(path_fields=(), parameters=("q", "source_ids", "limit", "offset"))
FETCH_ORDER = ViolationOrder(path_fields=("document_id",), parameters=("offset", "max_length"))


def violation(field: str, reason: Reason) -> FieldViolation:
    return FieldViolation(field, reason)


def test_the_reasons_are_the_four_values_of_the_design() -> None:
    assert {reason.value for reason in Reason} == {"type", "format", "range", "unknown_field"}


def test_a_violation_has_no_value() -> None:
    """値を持たない(A 5.2)。持つのは `field` と `reason` だけ。"""
    assert set(violation("q", Reason.RANGE).__dataclass_fields__) == {"field", "reason"}


def test_violations_follow_the_parameter_order_of_the_endpoint() -> None:
    shuffled = [
        violation("offset", Reason.RANGE),
        violation("limit", Reason.TYPE),
        violation("source_ids[0]", Reason.FORMAT),
        violation("q", Reason.RANGE),
    ]

    assert [v.field for v in order_violations(shuffled, SEARCH_ORDER)] == [
        "q",
        "source_ids[0]",
        "limit",
        "offset",
    ]


def test_unknown_fields_come_first_in_the_order_of_appearance() -> None:
    shuffled = [
        violation("limit", Reason.TYPE),
        violation("zeta", Reason.UNKNOWN_FIELD),
        violation("q", Reason.RANGE),
        violation("alpha", Reason.UNKNOWN_FIELD),
    ]

    assert [v.field for v in order_violations(shuffled, SEARCH_ORDER)] == [
        "zeta",
        "alpha",
        "q",
        "limit",
    ]


def test_the_path_violation_comes_before_the_unknown_fields() -> None:
    shuffled = [
        violation("max_length", Reason.RANGE),
        violation("sort", Reason.UNKNOWN_FIELD),
        violation("document_id", Reason.FORMAT),
        violation("offset", Reason.TYPE),
    ]

    assert [(v.field, v.reason.value) for v in order_violations(shuffled, FETCH_ORDER)] == [
        ("document_id", "format"),
        ("sort", "unknown_field"),
        ("offset", "type"),
        ("max_length", "range"),
    ]


def test_an_unknown_field_named_like_a_path_parameter_is_still_unknown() -> None:
    """`?document_id=x` は、パスの違反ではなく未知のパラメータ。"""
    ordered = order_violations(
        [violation("offset", Reason.TYPE), violation("document_id", Reason.UNKNOWN_FIELD)],
        FETCH_ORDER,
    )

    assert [(v.field, v.reason.value) for v in ordered] == [
        ("document_id", "unknown_field"),
        ("offset", "type"),
    ]


def test_the_items_of_source_ids_come_in_numeric_order_before_the_count() -> None:
    """添字は数値の順(`[2]` が `[10]` より前)で、件数の超過(添字なし)は添字つきの後ろ。"""
    shuffled = [
        violation("source_ids", Reason.RANGE),
        violation("source_ids[10]", Reason.FORMAT),
        violation("source_ids[2]", Reason.FORMAT),
        violation("limit", Reason.RANGE),
        violation("source_ids[0]", Reason.FORMAT),
    ]

    assert [v.field for v in order_violations(shuffled, SEARCH_ORDER)] == [
        "source_ids[0]",
        "source_ids[2]",
        "source_ids[10]",
        "source_ids",
        "limit",
    ]


def test_type_and_format_come_before_range_for_the_same_parameter() -> None:
    ordered = order_violations(
        [violation("q", Reason.RANGE), violation("q", Reason.FORMAT)], SEARCH_ORDER
    )

    assert [v.reason.value for v in ordered] == ["format", "range"]


def test_the_order_is_the_same_whatever_the_input_order() -> None:
    violations = [
        violation("sort", Reason.UNKNOWN_FIELD),
        violation("q", Reason.RANGE),
        violation("source_ids[1]", Reason.FORMAT),
        violation("source_ids", Reason.RANGE),
        violation("limit", Reason.TYPE),
        violation("offset", Reason.RANGE),
    ]

    expected = order_violations(violations, SEARCH_ORDER)
    assert order_violations(reversed(violations), SEARCH_ORDER) == expected
    assert expected == tuple(violations)


def test_the_result_is_a_tuple_and_the_input_is_not_changed() -> None:
    violations = [violation("offset", Reason.RANGE), violation("q", Reason.RANGE)]

    ordered = order_violations(violations, SEARCH_ORDER)

    assert isinstance(ordered, tuple)
    assert [v.field for v in violations] == ["offset", "q"]


def test_no_violations_are_an_empty_tuple() -> None:
    assert order_violations([], SEARCH_ORDER) == ()


def test_a_parameter_outside_the_order_is_a_programming_error() -> None:
    with pytest.raises(ValueError, match="not in the order"):
        order_violations([violation("max_length", Reason.RANGE)], SEARCH_ORDER)
