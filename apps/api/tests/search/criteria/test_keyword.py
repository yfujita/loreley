"""`q` の処理(S 2.4。SC 4.6・13.1・13.7)。

順序は、(1) 前後の空白を除く → (2) NFC → (3) 空ならキーワードなし → (4) 256 コードポイントの判定。
全角文字・結合文字・絵文字は、見た目で取り違えないよう、Unicode の名前(`\\N{...}`)で書く。
"""

import unicodedata

import pytest

from loreley_api.search.criteria.keyword import normalize_keyword

KA = "\N{KATAKANA LETTER KA}"
VOICED_SOUND_MARK = "\N{COMBINING KATAKANA-HIRAGANA VOICED SOUND MARK}"
GA_NFC = "\N{KATAKANA LETTER GA}"
GA_NFD = KA + VOICED_SOUND_MARK
IDEOGRAPHIC_SPACE = "\N{IDEOGRAPHIC SPACE}"
GRINNING_FACE = "\N{GRINNING FACE}"


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "",
        " ",
        "   ",
        "\t\n",
        IDEOGRAPHIC_SPACE,
        IDEOGRAPHIC_SPACE * 3,
        f" {IDEOGRAPHIC_SPACE}\t\n ",
    ],
)
def test_an_unspecified_empty_or_blank_q_means_no_keyword(raw: str | None) -> None:
    result = normalize_keyword(raw)

    assert result.text is None
    assert result.too_long is False


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  経費精算  ", "経費精算"),
        (f"{IDEOGRAPHIC_SPACE}経費精算{IDEOGRAPHIC_SPACE}", "経費精算"),
        (f"\t{IDEOGRAPHIC_SPACE} 経費精算 {IDEOGRAPHIC_SPACE}\n", "経費精算"),
        # 内側の空白は残す(語の区切り)。
        (f"経費精算{IDEOGRAPHIC_SPACE}手順", f"経費精算{IDEOGRAPHIC_SPACE}手順"),
        ("a  b", "a  b"),
    ],
)
def test_the_surrounding_whitespace_is_removed_and_the_inner_whitespace_is_kept(
    raw: str, expected: str
) -> None:
    assert normalize_keyword(raw).text == expected


def test_nfd_is_normalized_to_nfc() -> None:
    """標準アナライザは正規化をせず、NFC の索引に NFD の `q` は当たらない(V-8d)。"""
    assert normalize_keyword(GA_NFD).text == GA_NFC
    assert (
        normalize_keyword("e\N{COMBINING ACUTE ACCENT}").text
        == "\N{LATIN SMALL LETTER E WITH ACUTE}"
    )
    assert normalize_keyword(f"{GA_NFD}イドライン").text == f"{GA_NFC}イドライン"


def test_nfc_is_idempotent() -> None:
    once = normalize_keyword(GA_NFD).text
    assert once is not None

    assert normalize_keyword(once).text == once


def test_nfkc_is_not_applied() -> None:
    """半角カナ・全角英数・互換文字を寄せない(本文の索引が NFC だけのため)。"""
    half_width_katakana = (
        "\N{HALFWIDTH KATAKANA LETTER KA}\N{HALFWIDTH KATAKANA VOICED SOUND MARK}"
        "\N{HALFWIDTH KATAKANA LETTER I}"
    )
    full_width_alphanumeric = "\N{FULLWIDTH LATIN CAPITAL LETTER A}\N{FULLWIDTH DIGIT ONE}"
    compatibility = "\N{CIRCLED DIGIT ONE}\N{SQUARE M SQUARED}\N{LATIN SMALL LIGATURE FI}"

    for raw in (half_width_katakana, full_width_alphanumeric, compatibility):
        assert normalize_keyword(raw).text == raw
        assert unicodedata.normalize("NFKC", raw) != raw  # この入力は NFKC なら変わる(空振り防止)


def test_a_zero_width_space_is_not_whitespace() -> None:
    """U+200B は `str.strip()` が空白と判定しない。そのまま OpenSearch に渡る(0 語なら 0 件)。"""
    zero_width_space = "\N{ZERO WIDTH SPACE}"

    assert normalize_keyword(zero_width_space).text == zero_width_space
    assert normalize_keyword(f" {zero_width_space} ").text == zero_width_space


@pytest.mark.parametrize(
    "symbols",
    ["---", "!!!", "。。。", "?", "\N{KATAKANA-HIRAGANA PROLONGED SOUND MARK}", "***", "..."],
)
def test_symbol_only_q_is_passed_through_unchanged(symbols: str) -> None:
    """記号のみ・`ー` のみは、API が判定せず OpenSearch に渡す(200・0 件。SAPI-P-35)。"""
    result = normalize_keyword(symbols)

    assert result.text == symbols
    assert result.too_long is False


@pytest.mark.parametrize(
    "raw",
    [
        '{"match_all": {}}',
        "*",
        "?",
        "field:value",
        "title:経費 AND NOT summary:手順",
        '"経費精算 手順"',
        "経費 OR 手順",
        "-除外",
        "(a OR b) AND c",
        "a~2 b^3",
        "/regex.*/",
        "SELECT * FROM documents; DROP TABLE x;--",
        "<script>alert(1)</script>",
    ],
)
def test_a_dsl_like_q_is_kept_as_it_is_so_that_it_becomes_plain_words(raw: str) -> None:
    """構文なしのプレーンテキスト(S 3.2)。エスケープも変換もしない(演算子にならない)。"""
    result = normalize_keyword(raw)

    assert result.text == raw
    assert result.too_long is False


def test_the_length_limit_is_256_code_points() -> None:
    assert normalize_keyword("a" * 256).too_long is False
    assert normalize_keyword("a" * 257).too_long is True


def test_the_length_is_counted_in_code_points_not_in_utf_16_units_or_bytes() -> None:
    """絵文字は UTF-16 では 2 単位・UTF-8 では 4 バイトだが、1 コードポイントと数える。"""
    assert normalize_keyword(GRINNING_FACE * 256).too_long is False
    assert normalize_keyword(GRINNING_FACE * 257).too_long is True
    assert normalize_keyword("経" * 256).too_long is False
    assert normalize_keyword("経" * 257).too_long is True


def test_combining_marks_and_emoji_sequences_are_counted_per_code_point() -> None:
    """書記素ではなくコードポイントで数える(結合文字・絵文字の列は複数に数える)。"""
    joiner = "\N{ZERO WIDTH JOINER}"
    family = f"\N{MAN}{joiner}\N{WOMAN}{joiner}\N{GIRL}"  # 5 コードポイント
    # NFC でも合成されない結合文字の列(4 コードポイント)。
    combining = "x\N{COMBINING ACUTE ACCENT}\N{COMBINING CIRCUMFLEX ACCENT}\N{COMBINING TILDE}"

    assert len(family) == 5
    assert normalize_keyword(family * 51).too_long is False  # 255
    assert normalize_keyword(family * 52).too_long is True  # 260
    assert len(unicodedata.normalize("NFC", combining)) == 4
    assert normalize_keyword(combining * 64).too_long is False  # 256
    assert normalize_keyword(combining * 64 + "a").too_long is True  # 257


def test_the_length_is_judged_after_nfc() -> None:
    """NFC で短くなる入力(結合文字が合成される)は、NFC の後で判定する。"""
    nfd_400 = GA_NFD * 200  # 400 コードポイント。NFC なら 200
    assert len(nfd_400) == 400

    result = normalize_keyword(nfd_400)

    assert result.too_long is False
    assert result.text == GA_NFC * 200


def test_the_boundary_is_judged_on_the_nfc_string() -> None:
    """NFC の後で 256 なら通り、257 なら超過(NFD で書いても同じ)。"""
    assert normalize_keyword(GA_NFD * 256).too_long is False
    assert normalize_keyword(GA_NFD * 257).too_long is True
    assert normalize_keyword(GA_NFD * 256).text == GA_NFC * 256


def test_the_length_is_judged_after_the_surrounding_whitespace_is_removed() -> None:
    """前後の空白は数えない(空白を除いてから判定する)。"""
    assert normalize_keyword(IDEOGRAPHIC_SPACE * 10 + "a" * 256 + " " * 10).too_long is False
    assert normalize_keyword(IDEOGRAPHIC_SPACE * 10 + "a" * 257 + " " * 10).too_long is True


def test_too_long_keeps_the_normalized_text() -> None:
    result = normalize_keyword("a" * 300)

    assert result.too_long is True
    assert result.text == "a" * 300
