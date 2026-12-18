"""文字コードの決定と UTF-8 への変換(Web 設計書 9.5・13.1 の `charset`)。

`b"\\xa4\\xa4"` は、EUC-JP では「い」、CP932 では半角の「､､」になる。どちらの根拠が採られたかを
見分ける入力に使う。
"""

import codecs

import pytest

from loreley_crawler.connectors.web import charset
from loreley_crawler.connectors.web.charset import convert_to_utf8

AMBIGUOUS = b"\xa4\xa4"
AS_EUC_JP = "い"
AS_CP932 = "､､"
META_EUC_JP = b'<meta charset="euc-jp">'


def decode(
    received: bytes, *, http_charset: str | None = None, is_html: bool = False
) -> str | None:
    converted = convert_to_utf8(received, http_charset=http_charset, is_html=is_html)
    return None if converted is None else converted.decode("utf-8")


# --- 決定の順序 -------------------------------------------------------------------------------


def test_a_utf8_bom_wins_over_the_http_charset_and_is_removed() -> None:
    received = codecs.BOM_UTF8 + b"a"  # UTF-16LE としても復号できる長さ

    assert convert_to_utf8(received, http_charset="utf-16le", is_html=False) == b"a"


@pytest.mark.parametrize(
    "received",
    [
        codecs.BOM_UTF16_LE + "日本語".encode("utf-16-le"),
        codecs.BOM_UTF16_BE + "日本語".encode("utf-16-be"),
    ],
    ids=["le", "be"],
)
def test_utf16_with_a_bom_is_converted(received: bytes) -> None:
    assert decode(received, http_charset="shift_jis") == "日本語"


@pytest.mark.parametrize(
    "received",
    [
        codecs.BOM_UTF32_LE + "日本語".encode("utf-32-le"),
        codecs.BOM_UTF32_BE + "日本語".encode("utf-32-be"),
        codecs.BOM_UTF32_LE,
    ],
    ids=["le", "be", "bom-only"],
)
def test_utf32_with_a_bom_is_not_decoded_even_as_utf16(received: bytes) -> None:
    assert convert_to_utf8(received, http_charset="utf-16", is_html=True) is None


@pytest.mark.parametrize("escape", [b"\x1b$B", b"\x1b$@"])
def test_the_iso_2022_jp_escape_wins_over_the_declarations(escape: bytes) -> None:
    received = b'<meta charset="utf-8">' + escape + b'$"\x1b(B'

    assert decode(received, http_charset="utf-8", is_html=True) == '<meta charset="utf-8">あ'


@pytest.mark.parametrize(
    ("received", "decoded"),
    [
        pytest.param(b"\x1b(J\x5c\x1b(B", "¥", id="roman"),
        pytest.param(b"\x1b(I123\x1b(B", "ｱｲｳ", id="half-width-katakana"),
    ],
)
def test_the_other_escapes_select_iso_2022_jp(received: bytes, decoded: str) -> None:
    assert decode(received, http_charset="utf-8") == decoded


def test_iso_2022_jp_with_half_width_katakana_is_converted() -> None:
    received = "日本語ｱｲｳ".encode("iso2022_jp_ext")

    assert decode(received) == "日本語ｱｲｳ"


def test_an_escape_in_8bit_input_does_not_select_iso_2022_jp() -> None:
    received = "日本".encode() + b"\x1b$B"

    assert decode(received) == "日本\x1b$B"


def test_the_http_charset_wins_over_the_meta_declaration() -> None:
    received = META_EUC_JP + AMBIGUOUS

    assert decode(received, http_charset="shift_jis", is_html=True).endswith(AS_CP932)


def test_the_meta_declaration_wins_over_the_defaults() -> None:
    assert decode(META_EUC_JP + AMBIGUOUS, is_html=True).endswith(AS_EUC_JP)


def test_the_meta_declaration_is_read_only_for_html() -> None:
    assert decode(META_EUC_JP + AMBIGUOUS, is_html=False).endswith(AS_CP932)


def test_utf8_is_tried_before_cp932() -> None:
    assert decode("é".encode()) == "é"  # CP932 としても復号できるバイト列


def test_a_failed_strict_decode_moves_to_the_next_candidate() -> None:
    received = "日本語".encode("cp932")

    assert decode(received, http_charset="utf-8") == "日本語"
    assert decode(received, http_charset="euc-jp") == "日本語"


def test_an_unknown_label_is_ignored() -> None:
    assert decode("日本語".encode(), http_charset="x-unknown") == "日本語"
    assert decode("日本語".encode(), http_charset="") == "日本語"


# --- ラベルの表 -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "label",
    ["utf-8", "utf8", "unicode-1-1-utf-8", "unicode11utf8", "unicode20utf8", "x-unicode20utf8"],
)
def test_utf8_labels(label: str) -> None:
    # 宣言がなければ、meta の EUC-JP が先に成功する
    received = META_EUC_JP + "é".encode()

    assert decode(received, http_charset=label, is_html=True).endswith("é")
    assert not decode(received, is_html=True).endswith("é")


@pytest.mark.parametrize(
    "label",
    [
        "shift_jis",
        "shift-jis",
        "sjis",
        "ms_kanji",
        "csshiftjis",
        "windows-31j",
        "x-sjis",
        "ms932",
        " \tShift_JIS ",
    ],
)
def test_shift_jis_labels_use_cp932(label: str) -> None:
    received = META_EUC_JP + AMBIGUOUS

    assert decode(received, http_charset=label, is_html=True).endswith(AS_CP932)


@pytest.mark.parametrize("label", ["euc-jp", "cseucpkdfmtjapanese", "x-euc-jp", "EUC-JP"])
def test_euc_jp_labels(label: str) -> None:
    assert decode(AMBIGUOUS, http_charset=label) == AS_EUC_JP


@pytest.mark.parametrize("label", ["iso-2022-jp", "csiso2022jp"])
def test_iso_2022_jp_labels(label: str) -> None:
    # JIS X 0212 の指示(`ESC $ ( D`)だけの入力は、エスケープ列の判定に当たらず、宣言で決まる
    received = b"\x1b$(D\x30\x21\x1b(B"

    assert decode(received, http_charset=label) == received.decode("iso2022_jp_ext")
    assert decode(received) == received.decode("ascii")


@pytest.mark.parametrize(
    ("label", "received"),
    [
        ("utf-16", b"a\x00b\x00"),
        ("utf-16le", b"a\x00b\x00"),
        ("utf-16be", b"\x00a\x00b"),
    ],
)
def test_utf16_labels_without_a_bom(label: str, received: bytes) -> None:
    assert decode(received, http_charset=label) == "ab"


@pytest.mark.parametrize(
    "label", ["iso-8859-1", "latin1", "windows-1252", "us-ascii", "ascii", "cp1252"]
)
def test_latin1_family_declarations_do_not_use_cp1252(label: str) -> None:
    mislabelled_shift_jis = "日本語のページ".encode("cp932")
    real_latin1 = "café".encode("latin-1")
    meta = f"<meta charset={label}>".encode()

    assert decode(mislabelled_shift_jis, http_charset=label) == "日本語のページ"
    assert decode(meta + mislabelled_shift_jis, is_html=True).endswith("日本語のページ")
    assert decode(real_latin1, http_charset=label) is None


# --- CP932 と私用領域のガード -----------------------------------------------------------------


def test_cp932_vendor_characters_are_converted() -> None:
    text = "①㈱髙﨑ｱｲｳ\uff5e"

    assert decode(text.encode("cp932"), http_charset="shift_jis") == text


# 私用領域のガードのテストベクタ: (文字, 私用領域として扱うか)。
# 片方を変えたらもう片方も変える: Indexer の `tests/documents/extraction/test_decoding.py`。
# アプリをまたいで import できないので、両方に置く(Web 設計書 13.5)。
PRIVATE_USE_AREA_VECTORS = [
    pytest.param("\ue000", True, id="start-U+E000"),
    pytest.param("\uf8ff", True, id="end-U+F8FF"),
    pytest.param("\ue757", True, id="inside-U+E757-cp932-last"),
    pytest.param("\udfff", False, id="just-before-U+DFFF"),
    pytest.param("\uf900", False, id="just-after-U+F900"),
    pytest.param("あ", False, id="hiragana"),
    pytest.param("a", False, id="ascii"),
]


@pytest.mark.parametrize(("char", "is_private_use"), PRIVATE_USE_AREA_VECTORS)
def test_the_private_use_area_is_exactly_u_e000_to_u_f8ff(char: str, is_private_use: bool) -> None:
    assert charset._contains_private_use_char(f"前{char}後") is is_private_use


@pytest.mark.parametrize(
    ("raw", "decoded"),
    [
        pytest.param(b"\xf0\x40", "\ue000", id="start-U+E000"),
        pytest.param(b"\xf9\xfc", "\ue757", id="end-of-user-defined-area"),
    ],
)
@pytest.mark.parametrize("http_charset", [None, "shift_jis"])
def test_cp932_results_in_the_private_use_area_are_refused(
    raw: bytes, decoded: str, http_charset: str | None
) -> None:
    assert raw.decode("cp932") == decoded  # ベクタの前提(CP932 の写像)
    assert convert_to_utf8(raw, http_charset=http_charset, is_html=False) is None


def test_a_refused_declared_cp932_moves_to_the_next_candidate() -> None:
    received = "\U00010000".encode()
    assert "\ue000" <= received.decode("cp932")[0] <= "\uf8ff"

    assert decode(received, http_charset="shift_jis") == "\U00010000"


def test_the_private_use_check_applies_only_to_cp932() -> None:
    assert decode("\ue000".encode()) == "\ue000"


# --- 復号できない入力と決定性 -----------------------------------------------------------------


def test_euc_jp_with_nec_row_13_characters_is_not_decoded() -> None:
    # `①`(EUC-JP の 0xADA1)は Python の `euc_jp` にない
    received = b"\xad\xa1" + "日本語の漢字を含む文章です。".encode("euc_jp")

    assert convert_to_utf8(received, http_charset="euc-jp", is_html=False) is None


def test_binary_input_is_not_decoded() -> None:
    assert convert_to_utf8(b"\xff\x00\x80\xfd", http_charset=None, is_html=True) is None


def test_empty_input_is_converted_to_empty_output() -> None:
    assert convert_to_utf8(b"", http_charset=None, is_html=True) == b""


def test_the_conversion_is_deterministic_and_keeps_newlines_and_composition() -> None:
    text = "か\u3099\r\n\tが"
    received = text.encode()

    first = convert_to_utf8(received, http_charset=None, is_html=False)

    assert first == convert_to_utf8(received, http_charset=None, is_html=False) == received


# --- meta の prescan --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "head",
    [
        b'<meta charset="euc-jp">',
        b"<META CHARSET='EUC-JP'>",
        b"<meta charset=euc-jp>",
        b'<meta/charset="euc-jp"/>',
        b'<meta  charset = " euc-jp " >',
        b'<meta http-equiv="content-type" content="text/html; charset=euc-jp">',
        b"<meta content=\"text/html;charset='euc-jp'\" HTTP-EQUIV=Content-Type>",
        b'<meta http-equiv="Content-Type" content="text/html; charset=euc-jp; x=1">',
        b'<!DOCTYPE html><html lang="ja"><head><meta name="a" content="b"><meta charset=euc-jp>',
        b"<!--><meta charset=euc-jp>",
        b"<!-- x --><meta charset=euc-jp>",
        b'<?xml version="1.0"?></x><meta charset=euc-jp>',
        b"<meta charset=unknown><meta charset=euc-jp>",
        b"1 < 2 <meta charset=euc-jp>",
    ],
)
def test_the_prescan_finds_the_declaration(head: bytes) -> None:
    assert decode(head + AMBIGUOUS, is_html=True).endswith(AS_EUC_JP)


@pytest.mark.parametrize(
    "head",
    [
        b"<!-- <meta charset=euc-jp> -->",
        b"<!-- > <meta charset=euc-jp> -->",
        b"<!-- <meta charset=euc-jp>",
        b'<a title="<meta charset=euc-jp>">',
        b"<!DOCTYPE <meta charset=euc-jp>",
        b'<meta content="text/html; charset=euc-jp">',
        b'<meta name="x" content="text/html; charset=euc-jp">',
        b"<metadata charset=euc-jp>",
        b'<meta charset="euc-jp>',
        b" " * 1024 + b"<meta charset=euc-jp>",
        b" " * 1010 + b"<meta charset=euc-jp>",  # タグが 1,024 バイトの境をまたぐ
    ],
)
def test_the_prescan_ignores_what_is_not_a_declaration(head: bytes) -> None:
    assert decode(head + AMBIGUOUS, is_html=True).endswith(AS_CP932)


def test_a_utf16_declaration_in_meta_means_utf8() -> None:
    received = b'<meta charset="utf-16le">' + "é".encode()

    assert decode(received, is_html=True).endswith('le">é')
