"""Excel のセルの値の変換(arch 4.5.5)。"""

import pytest

from loreley_indexer.documents.extraction.office.excel_values import (
    NumberKind,
    format_number,
    number_format_kind,
    unescape_string,
)


@pytest.mark.parametrize("format_id", [*range(14, 23), *range(27, 37), 45, 47, *range(50, 59)])
def test_builtin_date_formats(format_id: int) -> None:
    assert number_format_kind(format_id, None) is NumberKind.DATE


def test_builtin_duration_and_other_formats() -> None:
    assert number_format_kind(46, None) is NumberKind.DURATION
    for format_id in (0, 1, 13, 23, 26, 37, 44, 48, 49, 59, 164):
        assert number_format_kind(format_id, None) is NumberKind.OTHER, format_id


@pytest.mark.parametrize(
    ("code", "kind"),
    [
        ("yyyy/mm/dd", NumberKind.DATE),
        ("H:MM", NumberKind.DATE),
        ('ggge"年"m"月"d"日"', NumberKind.DATE),
        ("[$-411]yyyy", NumberKind.DATE),
        # 和暦の年号だけの書式は、y・m・d・h・s を含まない。
        ("[$-411]ggge", NumberKind.OTHER),
        ("[h]:mm", NumberKind.DURATION),
        ("[mm]:ss", NumberKind.DURATION),
        ("[SS]", NumberKind.DURATION),
        ('0"時間"', NumberKind.OTHER),
        ('"days"0', NumberKind.OTHER),
        ("[Red]0", NumberKind.OTHER),
        ("[hm]0", NumberKind.OTHER),
        ("0\\d", NumberKind.OTHER),
        ("0_d", NumberKind.OTHER),
        ("0*s", NumberKind.OTHER),
        ("0;yyyy", NumberKind.OTHER),
        ("General", NumberKind.OTHER),
        ("@", NumberKind.OTHER),
        ("", NumberKind.OTHER),
        ("[" * 255, NumberKind.OTHER),
        ('"' * 255, NumberKind.OTHER),
    ],
)
def test_custom_format_codes(code: str, kind: NumberKind) -> None:
    assert number_format_kind(164, code) is kind


@pytest.mark.parametrize(
    ("serial", "expected"),
    [
        ("0", "00:00:00"),
        ("0.999999999", "23:59:59"),
        ("1", "1900-01-01"),
        ("59", "1900-02-28"),
        ("61", "1900-03-01"),
        ("59.999999999", "1900-02-28"),
        ("45000.000011574", "2023-03-15 00:00:01"),
        ("45000.999999999", "2023-03-16"),
        ("2958465", "9999-12-31"),
        # 範囲は秒に丸めた後で判定する。
        ("2958465.999999999", "2958466"),
        ("2958466", "2958466"),
        ("-0.000000001", "00:00:00"),
        ("-1", "-1"),
        ("1e300", "1e+300"),
        ("1E308", "1e+308"),
    ],
)
def test_dates(serial: str, expected: str) -> None:
    assert format_number(serial, NumberKind.DATE, is_date1904=False) == expected


@pytest.mark.parametrize(
    ("serial", "expected"),
    [
        ("0", "0:00:00"),
        ("1.25", "30:00:00"),
        ("100", "2400:00:00"),
        ("-0.5", "-0.5"),
        ("1E999", "1E999"),
        ("1E308", "1e+308"),
    ],
)
def test_durations(serial: str, expected: str) -> None:
    assert format_number(serial, NumberKind.DURATION, is_date1904=False) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("007", "007"),
        ("-12", "-12"),
        ("12345678901234567890", "12345678901234567890"),
        ("3.14", "3.14"),
        ("0.1", "0.1"),
        ("1E999", "1E999"),
        ("inf", "inf"),
        ("abc", "abc"),
        ("\uff11\uff12", "12"),
    ],
)
def test_other_numbers(value: str, expected: str) -> None:
    assert format_number(value, NumberKind.OTHER, is_date1904=False) == expected


@pytest.mark.parametrize(
    ("escaped", "expected"),
    [
        ("_x0000_a_x001F_", " a "),
        ("_x005F_x000D_", "_x000D_"),
        ("_x005f_", "_"),
        ("_x0041__x3042_", "_x0041__x3042_"),
        ("_x00_ _x000G_", "_x00_ _x000G_"),
    ],
)
def test_string_escapes_are_replaced_once_from_the_left(escaped: str, expected: str) -> None:
    assert unescape_string(escaped) == expected
