"""読めない値の扱い(SC 7.1)。"""

import pytest

from loreley_api.search.derivation.values import (
    read_bool,
    read_choice,
    read_instant_text,
    read_non_empty_str,
    read_str,
)


@pytest.mark.parametrize(("value", "expected"), [("a", "a"), ("", ""), (None, None), (1, None)])
def test_a_string_is_read_and_anything_else_is_missing(value: object, expected: str | None) -> None:
    assert read_str(value) == expected


@pytest.mark.parametrize("value", [["a"], {"a": 1}, b"a", 1.5, True])
def test_a_non_string_is_not_read_as_a_string(value: object) -> None:
    assert read_str(value) is None


@pytest.mark.parametrize(
    ("value", "expected"), [("a", "a"), (" ", " "), ("", None), (None, None), (1, None)]
)
def test_a_non_empty_string_is_read_and_an_empty_one_is_missing(
    value: object, expected: str | None
) -> None:
    assert read_non_empty_str(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"), [(True, True), (False, False), (None, None), (0, None), ("true", None)]
)
def test_a_boolean_is_read_only_from_a_boolean(value: object, expected: bool | None) -> None:
    assert read_bool(value) is expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2026-11-20T01:02:03.456Z", "2026-11-20T01:02:03.456Z"),
        ("2026-11-20T01:02:03Z", "2026-11-20T01:02:03.000Z"),
        ("2026-11-20T10:02:03.456789+09:00", "2026-11-20T01:02:03.456Z"),
        ("2026-11-20T01:02:03.456+00:00", "2026-11-20T01:02:03.456Z"),
    ],
)
def test_an_instant_with_a_timezone_becomes_a_utc_millisecond_string(
    value: str, expected: str
) -> None:
    assert read_instant_text(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "not a date",
        "2026-11-20T01:02:03",  # タイムゾーンなし
        "2026-11-20",
        "9999-12-31T23:59:59-05:00",  # UTC にすると範囲を超える
        1_700_000_000_000,
        True,
        ["2026-11-20T01:02:03Z"],
    ],
)
def test_an_unreadable_instant_is_missing(value: object) -> None:
    assert read_instant_text(value) is None


def test_a_choice_must_be_one_of_the_allowed_strings() -> None:
    choices = frozenset({"queued", "running"})

    assert read_choice("running", choices) == "running"
    assert read_choice("unknown", choices) is None
    assert read_choice(None, choices) is None
    assert read_choice(1, choices) is None
