"""本文の範囲の切り出し(SEP-02。SC 6.2・13.1)。コードポイント単位。"""

import pytest

from loreley_api.search.derivation.slice import ContentSlice, slice_content

# 1 コードポイントが UTF-16 で 2 単位になる文字(サロゲートペア)。
CJK_EXTENSION_B = "\N{CJK UNIFIED IDEOGRAPH-20BB7}"  # 𠮷
GRINNING_FACE = "\N{GRINNING FACE}"


def test_the_start_of_the_body_with_a_continuation() -> None:
    content = "経費精算の手順" + "あ" * 33  # 40 コードポイント

    assert slice_content(content, 0, 10) == ContentSlice(
        text=content[:10], length=10, total_length=40, next_offset=10
    )


def test_the_next_offset_leads_to_the_rest_of_the_body() -> None:
    content = "0123456789" * 3
    pieces: list[str] = []
    offset: int | None = 0
    while offset is not None:
        sliced = slice_content(content, offset, 7)
        pieces.append(sliced.text)
        offset = sliced.next_offset

    assert "".join(pieces) == content
    assert [len(piece) for piece in pieces] == [7, 7, 7, 7, 2]


def test_the_last_range_has_no_next_offset() -> None:
    sliced = slice_content("0123456789", 6, 100)

    assert sliced == ContentSlice(text="6789", length=4, total_length=10, next_offset=None)


def test_a_range_that_ends_exactly_at_the_end_has_no_next_offset() -> None:
    assert slice_content("0123456789", 5, 5).next_offset is None
    assert slice_content("0123456789", 5, 4).next_offset == 9


def test_the_whole_body_when_the_range_is_wide_enough() -> None:
    sliced = slice_content("abc", 0, 10_000)

    assert sliced == ContentSlice(text="abc", length=3, total_length=3, next_offset=None)


@pytest.mark.parametrize("extra", [0, 1, 1_000, 2**63 - 1, 2**64])
def test_an_offset_at_or_beyond_the_end_is_an_empty_range_without_error(extra: int) -> None:
    """全長・全長 + 1・int64 の最大: 200・`content=""`・`next_offset=null`(S 4.3)。"""
    content = "0123456789"

    sliced = slice_content(content, len(content) + extra, 100)

    assert sliced == ContentSlice(text="", length=0, total_length=10, next_offset=None)


def test_the_largest_offset_with_the_largest_length_is_still_an_empty_range() -> None:
    sliced = slice_content("abc", 9_223_372_036_854_775_807, 100_000)

    assert sliced == ContentSlice(text="", length=0, total_length=3, next_offset=None)


def test_an_empty_body_is_an_empty_range_with_a_zero_length() -> None:
    """本文が空の文書は `total_length=0`(本文なしの `null` とは別)。"""
    assert slice_content("", 0, 10) == ContentSlice(
        text="", length=0, total_length=0, next_offset=None
    )


def test_the_offset_and_the_length_count_code_points_not_utf_16_units() -> None:
    content = CJK_EXTENSION_B * 3 + GRINNING_FACE * 3  # UTF-16 では 12 単位、コードポイントでは 6

    sliced = slice_content(content, 2, 3)

    assert sliced == ContentSlice(
        text=CJK_EXTENSION_B + GRINNING_FACE * 2, length=3, total_length=6, next_offset=5
    )


def test_a_combining_sequence_can_be_cut_in_the_middle() -> None:
    """書記素は考慮しない(結合文字・絵文字の列の途中で切れうる。SAPI-P-29)。"""
    content = "e\N{COMBINING ACUTE ACCENT}x"

    assert slice_content(content, 0, 1).text == "e"
    assert slice_content(content, 1, 1).text == "\N{COMBINING ACUTE ACCENT}"
    assert slice_content(content, 0, 100).total_length == 3

    family = "\N{MAN}\N{ZERO WIDTH JOINER}\N{WOMAN}"
    assert slice_content(family, 0, 2).text == "\N{MAN}\N{ZERO WIDTH JOINER}"


def test_a_lone_surrogate_in_the_body_counts_as_one_code_point() -> None:
    """壊れた本文でも、例外にならず 1 コードポイントと数える。"""
    content = "a\ud800b"

    assert slice_content(content, 1, 1) == ContentSlice(
        text="\ud800", length=1, total_length=3, next_offset=2
    )


def test_the_total_length_is_the_length_of_the_whole_body_whatever_the_range() -> None:
    content = "x" * 1_234

    assert {
        slice_content(content, offset, 10).total_length for offset in (0, 600, 1_233, 5_000)
    } == {1_234}


def test_a_large_body_is_cut_at_the_maximum_length() -> None:
    content = "あ" * 150_000

    sliced = slice_content(content, 0, 100_000)

    assert sliced.length == 100_000
    assert sliced.total_length == 150_000
    assert sliced.next_offset == 100_000


@pytest.mark.parametrize(("offset", "max_length"), [(-1, 10), (0, 0), (0, -1)])
def test_a_value_that_the_input_rules_exclude_is_a_programming_error(
    offset: int, max_length: int
) -> None:
    """`criteria` が弾く値。負の `offset` は末尾からの切り出しになってしまうため、拒否する。"""
    with pytest.raises(ValueError, match="offset must not be negative"):
        slice_content("abc", offset, max_length)
