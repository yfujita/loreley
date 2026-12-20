"""`digest`(SC 5.4。SC 13.1 の「`digest` の組み立て」)。

1 断片は、目印を除いたプレーンな文字列にし、最大長(300 コードポイント)を超えるときだけ
最初の当たりが入る窓で切り出す。長さ・位置はコードポイントで数える。
"""

import re

import pytest

from loreley_api.search.base.constants import MAX_DIGEST_FRAGMENT_LENGTH
from loreley_api.search.base.models import HighlightMarks
from loreley_api.search.derivation.digest import cut_fragment, digest_of
from tests.search.factories import HIGHLIGHT_MARKS

N = MAX_DIGEST_FRAGMENT_LENGTH
MARKS = HIGHLIGHT_MARKS
# 別の要求の目印(乱数が違う)。この要求の `digest` からは除かない。
OTHER_MARKS = HighlightMarks(start="\ue000fedcba9876543210", end="\ue001fedcba9876543210")


def body_of(length: int) -> str:
    """切り出す位置を取り違えたら内容が変わるよう、位置ごとに文字が違う本文(目印を含まない)。"""
    return "".join(chr(0x4E00 + index % 5000) for index in range(length))


def mark_range(text: str, hit_start: int, hit_length: int) -> str:
    """`text` の `[hit_start, hit_start + hit_length)` を、この要求の目印で囲む。"""
    hit_end = hit_start + hit_length
    return f"{text[:hit_start]}{MARKS.start}{text[hit_start:hit_end]}{MARKS.end}{text[hit_end:]}"


def cut(fragment: str) -> str:
    return cut_fragment(fragment, MARKS)


# --- 並びと件数(digest_of) ---


def test_the_fragments_keep_their_order_and_number() -> None:
    fragments = [f"断片{index}" for index in range(10)]

    assert digest_of(fragments, MARKS) == tuple(fragments)


def test_no_fragment_is_an_empty_digest() -> None:
    """本文がない(`extract_failed`)・当たりも先頭もない場合は `[]`。"""
    assert digest_of((), MARKS) == ()
    assert digest_of([], MARKS) == ()


def test_the_fragments_are_not_trimmed_joined_or_deduplicated() -> None:
    fragments = [" 前後に空白 ", "", "同じ", "同じ", "\n改行\n"]

    assert digest_of(fragments, MARKS) == tuple(fragments)


def test_an_empty_fragment_stays_empty() -> None:
    assert cut("") == ""


def test_markup_like_text_stays_as_plain_text() -> None:
    """HTML ではなくテキスト。表示側がエスケープする(S 2.2)ので、API は変換しない。"""
    fragments = ["<script>alert(1)</script>", "a &amp; b", "<em>x</em>"]

    assert digest_of(fragments, MARKS) == tuple(fragments)


def test_the_result_is_a_tuple_independent_of_the_input_list() -> None:
    fragments = ["a"]
    digest = digest_of(fragments, MARKS)

    fragments.append("b")

    assert digest == ("a",)
    assert isinstance(digest, tuple)


def test_each_fragment_is_cut_independently_and_the_number_does_not_change() -> None:
    long_fragment = body_of(1_000)
    fragments = ["短い", f"前{MARKS.start}当たり{MARKS.end}後", long_fragment, ""]

    digest = digest_of(fragments, MARKS)

    assert digest == ("短い", "前当たり後", long_fragment[:N], "")


# --- 手順 1・2: 目印を除いた長さが最大長以下ならそのまま ---


def test_the_marks_are_removed_and_the_text_is_otherwise_unchanged() -> None:
    assert (
        cut(f"経費精算の{MARKS.start}手順{MARKS.end}は次のとおり") == "経費精算の手順は次のとおり"
    )


@pytest.mark.parametrize("length", [N - 1, N])
def test_a_fragment_not_longer_than_the_maximum_is_returned_whole(length: int) -> None:
    plain = body_of(length)

    assert cut(plain) == plain
    assert cut(mark_range(plain, 10, 5)) == plain


def test_the_length_is_counted_after_the_marks_are_removed() -> None:
    """目印を含めると 300 を超えるが、除いた長さは 300 なので切らない(通常の断片の経路)。"""
    plain = body_of(N)
    fragment = mark_range(plain, 100, 20)
    assert len(fragment) > N

    assert cut(fragment) == plain


def test_a_fragment_of_only_the_marks_is_empty() -> None:
    assert cut(f"{MARKS.start}{MARKS.end}") == ""


# --- 手順 3: 開始の目印がなければ先頭から ---


def test_a_long_fragment_without_marks_is_cut_from_the_head() -> None:
    plain = body_of(N + 1)

    assert cut(plain) == plain[:N]


def test_a_very_long_fragment_without_marks_is_cut_from_the_head() -> None:
    """区切りのない連続では OpenSearch の断片が本文全体になる(SAPI-F-5)。"""
    plain = body_of(1_507)

    assert cut(plain) == plain[:N]
    assert len(cut(body_of(500_000))) == N


def test_a_fragment_with_only_an_end_mark_is_cut_from_the_head() -> None:
    plain = body_of(1_000)
    fragment = f"{plain[:600]}{MARKS.end}{plain[600:]}"

    assert cut(fragment) == plain[:N]


# --- 手順 4〜6: 最初の当たりを中心に切り出す ---


def test_the_hit_is_put_in_the_middle_of_the_window() -> None:
    plain = body_of(2_000)
    hit_start, hit_length = 1_000, 10

    result = cut(mark_range(plain, hit_start, hit_length))

    start = hit_start - (N - hit_length) // 2
    assert result == plain[start : start + N]
    assert plain[hit_start : hit_start + hit_length] in result


def test_the_window_keeps_the_hit_for_every_position_of_the_hit() -> None:
    plain = body_of(1_000)
    hit_length = 7

    for hit_start in range(0, len(plain) - hit_length + 1, 13):
        result = cut(mark_range(plain, hit_start, hit_length))

        assert len(result) == N
        assert result in plain
        assert plain[hit_start : hit_start + hit_length] in result


@pytest.mark.parametrize("hit_length", [N - 1, N, N + 1])
def test_the_boundary_of_the_hit_length_around_the_maximum(hit_length: int) -> None:
    """当たりが 299 は中央に置き(窓の前に 0 文字)、300・301 は当たりの先頭から 300。"""
    plain = body_of(2_000)
    hit_start = 1_000

    result = cut(mark_range(plain, hit_start, hit_length))

    start = hit_start - (N - hit_length) // 2 if hit_length < N else hit_start
    assert result == plain[start : start + N]


def test_a_hit_longer_than_the_maximum_starts_the_window_at_the_start_of_the_hit() -> None:
    plain = body_of(2_000)

    result = cut(mark_range(plain, 500, 600))

    assert result == plain[500 : 500 + N]


def test_the_window_is_moved_to_the_head_when_the_hit_is_near_it() -> None:
    plain = body_of(1_000)

    result = cut(mark_range(plain, 3, 5))

    assert result == plain[:N]


def test_the_window_is_moved_to_the_tail_when_the_hit_is_near_it() -> None:
    plain = body_of(1_000)

    result = cut(mark_range(plain, 990, 5))

    assert result == plain[-N:]
    assert len(result) == N


@pytest.mark.parametrize("shift", [-1, 0, 1])
def test_the_window_start_around_zero(shift: int) -> None:
    """`start` がちょうど 0 になる位置と、その前後 1 ずれた位置。"""
    plain = body_of(1_000)
    hit_length = 10
    hit_start = (N - hit_length) // 2 + shift

    result = cut(mark_range(plain, hit_start, hit_length))

    assert result == plain[max(0, shift) : max(0, shift) + N]


@pytest.mark.parametrize("shift", [-1, 0, 1])
def test_the_window_start_around_the_last_possible_position(shift: int) -> None:
    """`start` がちょうど `len(plain) - N` になる位置と、その前後 1 ずれた位置。"""
    plain = body_of(1_000)
    hit_length = 10
    last_start = len(plain) - N
    hit_start = last_start + (N - hit_length) // 2 + shift

    result = cut(mark_range(plain, hit_start, hit_length))

    expected_start = min(last_start + shift, last_start)
    assert result == plain[expected_start : expected_start + N]


def test_the_length_is_always_the_maximum_when_the_plain_text_is_longer() -> None:
    plain = body_of(N + 1)

    for hit_start in range(0, len(plain) - 1):
        assert len(cut(mark_range(plain, hit_start, 1))) == N


def test_many_hits_in_the_window_do_not_make_the_window_shorter() -> None:
    """窓の中に目印が多くても、目印を先にすべて除くので、常に最大長を返す(SAA-U-13 (3))。"""
    plain = body_of(2_000)
    fragment = "".join(
        f"{MARKS.start}{character}{MARKS.end}"
        if 1_000 <= index < 1_200 and index % 2 == 0
        else character
        for index, character in enumerate(plain)
    )

    result = cut(fragment)

    start = 1_000 - (N - 1) // 2
    assert result == plain[start : start + N]


def test_a_hit_without_an_end_mark_has_zero_length() -> None:
    plain = body_of(1_000)
    fragment = f"{plain[:500]}{MARKS.start}{plain[500:]}"

    result = cut(fragment)

    start = 500 - N // 2
    assert result == plain[start : start + N]


def test_a_hit_of_zero_length_is_in_the_middle() -> None:
    plain = body_of(1_000)

    assert cut(mark_range(plain, 500, 0)) == plain[500 - N // 2 : 500 - N // 2 + N]


def test_an_empty_mark_pair_before_a_later_hit_decides_the_window() -> None:
    """ICU 正規化で展開される文字の直前に、当たりの長さが 0 の組が出ることがある(SC 5.4)。"""
    plain = body_of(2_000)
    fragment = (
        f"{plain[:500]}{MARKS.start}{MARKS.end}{plain[500:1_500]}"
        f"{MARKS.start}{plain[1_500:1_505]}{MARKS.end}{plain[1_505:]}"
    )

    assert cut(fragment) == plain[500 - N // 2 : 500 - N // 2 + N]


def test_only_the_first_hit_decides_the_window_and_a_later_hit_may_be_outside() -> None:
    plain = body_of(2_000)
    fragment = (
        f"{plain[:100]}{MARKS.start}{plain[100:105]}{MARKS.end}{plain[105:1_500]}"
        f"{MARKS.start}{plain[1_500:1_505]}{MARKS.end}{plain[1_505:]}"
    )

    result = cut(fragment)

    start = max(0, 100 - (N - 5) // 2)
    assert result == plain[start : start + N]
    assert plain[1_500:1_505] not in result


def test_marks_before_the_first_hit_are_not_counted_in_the_positions() -> None:
    """最初の開始の目印より前に終了の目印だけがあっても、位置は目印を除いた座標で数える。"""
    plain = body_of(2_000)
    fragment = f"{plain[:300]}{MARKS.end}{plain[300:1_000]}{MARKS.start}{plain[1_000:1_010]}"
    fragment += f"{MARKS.end}{plain[1_010:]}"

    result = cut(fragment)

    start = 1_000 - (N - 10) // 2
    assert result == plain[start : start + N]


def test_another_mark_between_the_first_start_and_its_end_is_not_counted_in_the_hit() -> None:
    """`h` は目印をすべて除いた長さ。間にある別の目印の文字数を、当たりの長さに入れない。"""
    plain = body_of(2_000)
    hit_start, hit_length = 1_000, 10
    inside = plain[hit_start : hit_start + hit_length]
    fragment = (
        f"{plain[:hit_start]}{MARKS.start}{inside[:4]}{MARKS.start}{inside[4:]}{MARKS.end}"
        f"{plain[hit_start + hit_length :]}"
    )

    result = cut(fragment)

    start = hit_start - (N - hit_length) // 2
    assert result == plain[start : start + N]


# --- 本文にある U+E000・U+E001・他の要求の目印は残る ---


def test_u_e000_and_u_e001_in_the_text_stay_and_do_not_move_the_window() -> None:
    plain = body_of(2_000)
    plain = plain[:900] + "\ue000\ue001" + plain[900:]
    hit_start, hit_length = 1_000, 10

    result = cut(mark_range(plain, hit_start, hit_length))

    start = hit_start - (N - hit_length) // 2
    assert result == plain[start : start + N]
    assert "\ue000\ue001" in result


def test_the_marks_of_another_request_stay_in_the_result() -> None:
    plain = body_of(2_000)
    plain = plain[:900] + OTHER_MARKS.start + "x" + OTHER_MARKS.end + plain[900:]
    hit_start, hit_length = 1_000, 10

    result = cut(mark_range(plain, hit_start, hit_length))

    start = hit_start - (N - hit_length) // 2
    assert result == plain[start : start + N]
    assert OTHER_MARKS.start in result
    assert OTHER_MARKS.end in result


def test_the_marks_of_another_request_stay_in_a_short_fragment() -> None:
    fragment = f"a{OTHER_MARKS.start}b{OTHER_MARKS.end}c"

    assert cut(fragment) == fragment


# --- コードポイント単位 ---


def test_non_bmp_characters_count_as_one_and_are_never_split() -> None:
    plain = "\N{GRINNING FACE}" * 1_000
    assert len(plain) == 1_000

    result = cut(mark_range(plain, 500, 2))

    assert len(result) == N
    assert result == "\N{GRINNING FACE}" * N
    result.encode("utf-8")  # 孤立サロゲートがあれば失敗する


def test_non_bmp_characters_before_the_hit_do_not_shift_the_window() -> None:
    prefix = "\N{GRINNING FACE}" * 400
    plain = prefix + body_of(600)
    hit_start, hit_length = 700, 10

    result = cut(mark_range(plain, hit_start, hit_length))

    start = hit_start - (N - hit_length) // 2
    assert result == plain[start : start + N]
    assert plain[hit_start : hit_start + hit_length] in result


def test_combining_characters_are_counted_one_by_one() -> None:
    """書記素は考慮しない(結合文字の途中で切れうる)。"""
    plain = "か\N{COMBINING KATAKANA-HIRAGANA VOICED SOUND MARK}" * 400

    assert cut(plain) == plain[:N]
    assert len(cut(plain)) == N


# --- どの分岐でも ---


@pytest.mark.parametrize(
    "fragment",
    [
        "",
        "短い",
        body_of(N),
        body_of(N + 1),
        body_of(5_000),
        mark_range(body_of(5_000), 0, 1),
        mark_range(body_of(5_000), 4_999, 1),
        mark_range(body_of(5_000), 100, 1_000),
        f"{MARKS.start}{MARKS.end}",
        f"{MARKS.end}{body_of(1_000)}",
        f"{body_of(1_000)}{MARKS.start}",
    ],
)
def test_the_result_is_at_most_the_maximum_has_no_mark_and_is_a_substring(fragment: str) -> None:
    plain = fragment.replace(MARKS.start, "").replace(MARKS.end, "")

    result = cut(fragment)

    assert len(result) <= N
    assert MARKS.start not in result
    assert MARKS.end not in result
    assert result in plain


def test_the_marks_are_found_only_by_the_exact_string_of_this_request() -> None:
    """乱数の部分が違えば、同じ文字で始まっていても目印ではない。"""
    assert re.fullmatch(r"\ue000[0-9a-f]{16}", MARKS.start)
    assert OTHER_MARKS.start != MARKS.start
    assert cut(f"x{OTHER_MARKS.start}y") == f"x{OTHER_MARKS.start}y"


def test_the_window_for_known_numbers() -> None:
    """期待値を式でなく数値で固定する(実装の式の写しにしない)。窓は 855 から(1000 - 290 // 2)。"""
    plain = body_of(2000)

    assert cut(mark_range(plain, 1000, 10)) == plain[855:1155]


def test_the_end_mark_is_found_by_the_exact_string_of_this_request() -> None:
    """当たりの中に本文の U+E001 があっても、終了の目印は乱数つきの完全な文字列で探す。"""
    plain = body_of(1000)
    plain = plain[:500] + "\ue001" + plain[501:]

    result = cut(mark_range(plain, 480, 40))

    # 当たりは 40 コードポイント(本文の U+E001 を含む)なので、窓は 350 から(480 - 260 // 2)。
    assert result == plain[350:650]
