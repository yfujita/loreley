"""整数のパラメータの表記と範囲(S 2.4)。

全角数字などは、見た目で取り違えないよう、Unicode の名前(`\\N{...}`)で書く。
"""

import pytest

from loreley_api.search.base.violations import FieldViolation, Reason
from loreley_api.search.criteria.integers import (
    NOT_AN_INTEGER,
    IntegerReading,
    NotAnInteger,
    parse_integer_notation,
    read_bounded_integer,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("0", 0),
        ("1", 1),
        ("10", 10),
        ("-1", -1),
        ("-0", 0),
        # 先頭の `0` は許す。
        ("007", 7),
        ("-007", -7),
        ("0000", 0),
        ("9223372036854775807", 9_223_372_036_854_775_807),
        ("9223372036854775808", 9_223_372_036_854_775_808),
        ("-9223372036854775808", -9_223_372_036_854_775_808),
    ],
)
def test_a_decimal_integer_is_read(text: str, expected: int) -> None:
    assert parse_integer_notation(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "",
        " ",
        "+1",
        " 1",
        "1 ",
        "1\n",
        "\n1",
        "1_0",
        "1.0",
        "1e3",
        "0x10",
        "abc",
        "-",
        "--1",
        "-+1",
        "1-",
        "\N{FULLWIDTH DIGIT ONE}\N{FULLWIDTH DIGIT TWO}",  # 全角数字
        "\N{ARABIC-INDIC DIGIT ONE}\N{ARABIC-INDIC DIGIT TWO}",  # アラビア・インドの数字
        "\N{CIRCLED DIGIT TWO}",
        "1,000",
        "\N{SUPERSCRIPT ONE}",  # 上付きの 1
    ],
)
def test_a_non_integer_notation_is_not_an_integer(text: str) -> None:
    assert parse_integer_notation(text) is NOT_AN_INTEGER


def test_a_very_long_number_is_still_an_integer_that_is_out_of_range() -> None:
    """`int()` は桁数の多い文字列で `ValueError` になる。型の違反にせず、範囲外の整数にする。"""
    just_over = parse_integer_notation("99999999999999999999")  # 20 桁(S 4.5 の例)
    assert isinstance(just_over, int)
    assert just_over > 9_223_372_036_854_775_807
    huge = parse_integer_notation("9" * 5000)
    huge_negative = parse_integer_notation("-" + "9" * 5000)

    assert isinstance(huge, int)
    assert huge > 9_223_372_036_854_775_807
    assert isinstance(huge_negative, int)
    assert huge_negative < 0


def test_leading_zeros_do_not_make_a_number_out_of_range() -> None:
    assert parse_integer_notation("0" * 5000 + "5") == 5
    assert parse_integer_notation("-" + "0" * 5000 + "5") == -5
    assert parse_integer_notation("0" * 5000) == 0


@pytest.mark.parametrize("raw", [1, 10, 100, 0, -5, 2**70])
def test_a_number_is_read_as_it_is_by_the_bounded_reader(raw: int) -> None:
    reading = read_bounded_integer("limit", raw, default=10, minimum=-5, maximum=2**70)

    assert reading == IntegerReading(raw, None)


def test_an_unspecified_value_uses_the_default() -> None:
    assert read_bounded_integer("limit", None, default=10, minimum=1, maximum=100) == (
        IntegerReading(10, None)
    )


def test_a_non_integer_is_a_type_violation_and_never_a_range_violation() -> None:
    reading = read_bounded_integer("limit", NotAnInteger(), default=10, minimum=1, maximum=100)

    assert reading.violation == FieldViolation("limit", Reason.TYPE)


@pytest.mark.parametrize("raw", [0, -1, 101, 2**64, -(2**64)])
def test_a_number_outside_the_bounds_is_a_range_violation(raw: int) -> None:
    reading = read_bounded_integer("limit", raw, default=10, minimum=1, maximum=100)

    assert reading.violation == FieldViolation("limit", Reason.RANGE)


@pytest.mark.parametrize("raw", [1, 100])
def test_the_bounds_are_inclusive(raw: int) -> None:
    assert read_bounded_integer("limit", raw, default=10, minimum=1, maximum=100).violation is None


@pytest.mark.parametrize("raw", [True, False])
def test_a_boolean_is_a_type_violation_not_a_number(raw: bool) -> None:
    """`bool` は `int` の子だが、`1`・`0` として受けない。"""
    reading = read_bounded_integer("limit", raw, default=10, minimum=0, maximum=100)

    assert reading.violation == FieldViolation("limit", Reason.TYPE)
