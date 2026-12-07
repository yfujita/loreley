"""SEP-01 の検索条件(S 3.1・3.6)。違反はすべて集め、S 2.4 の並びにする(SAM-U-1)。"""

import itertools

import pytest

from loreley_api.search.base.errors import InvalidCriteriaError
from loreley_api.search.base.models import SearchCriteria
from loreley_api.search.criteria.integers import NOT_AN_INTEGER, parse_integer_notation
from loreley_api.search.criteria.search import read_search_criteria


def read(
    *,
    q: str | None = None,
    source_ids: tuple[str, ...] = (),
    limit: str | None = None,
    offset: str | None = None,
    unknown_fields: tuple[str, ...] = (),
) -> SearchCriteria:
    """ルーターと同じく、整数は文字列の表記から読む(`None` は未指定)。"""
    return read_search_criteria(
        q=q,
        source_ids=source_ids,
        limit=None if limit is None else parse_integer_notation(limit),
        offset=None if offset is None else parse_integer_notation(offset),
        unknown_fields=unknown_fields,
    )


def violations_of(**kwargs: object) -> list[tuple[str, str]]:
    with pytest.raises(InvalidCriteriaError) as raised:
        read(**kwargs)
    return [(v.field, v.reason.value) for v in raised.value.violations]


# --- 正常 ---


def test_everything_omitted_is_a_keyword_less_first_page_of_ten() -> None:
    assert read() == SearchCriteria(keyword=None, source_ids=(), limit=10, offset=0)


def test_valid_values_are_kept() -> None:
    criteria = read(q=" 経費精算 手順 ", source_ids=("docs-share", "wiki"), limit="3", offset="20")

    assert criteria == SearchCriteria(
        keyword="経費精算 手順", source_ids=("docs-share", "wiki"), limit=3, offset=20
    )


def test_the_keyword_is_normalized_and_blank_means_no_keyword() -> None:
    nfd = "\N{KATAKANA LETTER KA}\N{COMBINING KATAKANA-HIRAGANA VOICED SOUND MARK}"

    assert read(q=nfd).keyword == "\N{KATAKANA LETTER GA}"
    assert read(q="\N{IDEOGRAPHIC SPACE} ").keyword is None
    assert read(q="").keyword is None


NFD_GA = "\N{HIRAGANA LETTER KA}\N{COMBINING KATAKANA-HIRAGANA VOICED SOUND MARK}"
NFC_GA = "\N{HIRAGANA LETTER GA}"


@pytest.mark.parametrize(
    "q",
    [
        NFD_GA * 200,  # 生の長さ 400・NFC の後 200
        NFD_GA * 256,  # 生の長さ 512・NFC の後 256(上限ちょうど)
        "a" * 256,
        " " * 10 + "a" * 256 + " " * 10,  # 空白を除いた後で 256
    ],
)
def test_the_length_of_q_is_judged_after_trimming_and_nfc(q: str) -> None:
    assert read(q=q).keyword is not None


def test_the_keyword_of_nfd_input_is_the_composed_text() -> None:
    assert read(q=NFD_GA * 200).keyword == NFC_GA * 200


def test_q_over_the_limit_after_nfc_is_a_range_violation() -> None:
    assert violations_of(q=NFD_GA * 257) == [("q", "range")]


@pytest.mark.parametrize(
    ("limit", "offset"),
    [("1", "0"), ("100", "0"), ("100", "9900"), ("1", "9999"), ("10", "9990"), ("007", "0010")],
)
def test_the_boundaries_of_limit_offset_and_the_window_are_accepted(
    limit: str, offset: str
) -> None:
    criteria = read(limit=limit, offset=offset)

    assert criteria.limit == int(limit)
    assert criteria.offset == int(offset)
    assert criteria.limit + criteria.offset <= 10_000


def test_the_source_ids_are_kept_in_order_with_duplicates() -> None:
    assert read(source_ids=("b", "a", "b")).source_ids == ("b", "a", "b")


def test_fifty_source_ids_are_accepted_even_if_they_repeat() -> None:
    assert len(read(source_ids=("a",) * 50).source_ids) == 50


# --- S 3.6 の対応表の全行 ---


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({"unknown_fields": ("sort",)}, [("sort", "unknown_field")]),
        ({"unknown_fields": ("mime_types",)}, [("mime_types", "unknown_field")]),
        ({"unknown_fields": ("source_ids[]",)}, [("source_ids[]", "unknown_field")]),
        ({"q": "a" * 257}, [("q", "range")]),
        ({"source_ids": ("Docs Share",)}, [("source_ids[0]", "format")]),
        ({"source_ids": ("ok", "")}, [("source_ids[1]", "format")]),
        ({"source_ids": ("a,b",)}, [("source_ids[0]", "format")]),
        ({"source_ids": ("a\n",)}, [("source_ids[0]", "format")]),
        ({"source_ids": ("a" * 257,)}, [("source_ids[0]", "format")]),
        ({"source_ids": ("a",) * 51}, [("source_ids", "range")]),
        ({"limit": "abc"}, [("limit", "type")]),
        ({"limit": ""}, [("limit", "type")]),
        ({"limit": "+1"}, [("limit", "type")]),
        ({"limit": "1.0"}, [("limit", "type")]),
        ({"limit": "0"}, [("limit", "range")]),
        ({"limit": "-1"}, [("limit", "range")]),
        ({"limit": "101"}, [("limit", "range")]),
        ({"offset": "abc"}, [("offset", "type")]),
        ({"offset": ""}, [("offset", "type")]),
        ({"offset": "-1"}, [("offset", "range")]),
        # int64 を超える値は、型ではなく範囲(S 2.4)。
        ({"offset": "99999999999999999999"}, [("offset", "range")]),
        ({"offset": "9223372036854775808"}, [("offset", "range")]),
        ({"offset": "9" * 5000}, [("offset", "range")]),
        ({"limit": "9" * 5000}, [("limit", "range")]),
        ({"limit": "-" + "9" * 5000}, [("limit", "range")]),
        # `offset + limit` が 10,000 を超える(違反は `offset` に付く)。
        ({"limit": "100", "offset": "9950"}, [("offset", "range")]),
        ({"limit": "2", "offset": "9999"}, [("offset", "range")]),
        ({"offset": "10000"}, [("offset", "range")]),  # 既定の limit 10 でも超える
        ({"limit": "1", "offset": "10000"}, [("offset", "range")]),
        ({"limit": "10", "offset": "9991"}, [("offset", "range")]),
    ],
)
def test_each_row_of_the_input_table_is_a_violation(
    kwargs: dict[str, object], expected: list[tuple[str, str]]
) -> None:
    assert violations_of(**kwargs) == expected


def test_a_boolean_limit_is_a_type_violation() -> None:
    with pytest.raises(InvalidCriteriaError) as raised:
        read_search_criteria(q=None, source_ids=(), limit=True, offset=None)

    assert [(v.field, v.reason.value) for v in raised.value.violations] == [("limit", "type")]


def test_the_largest_offset_alone_is_out_of_the_window_not_a_type_violation() -> None:
    assert violations_of(offset="9223372036854775807") == [("offset", "range")]


# --- 違反の並び(S 2.4。S 3.7 の例 5) ---


def test_the_example_of_the_design_document_comes_in_the_documented_order() -> None:
    """`GET /documents?sort=score&source_ids=Docs Share&limit=abc`(S 3.7 例 5)。"""
    assert violations_of(unknown_fields=("sort",), source_ids=("Docs Share",), limit="abc") == [
        ("sort", "unknown_field"),
        ("source_ids[0]", "format"),
        ("limit", "type"),
    ]


def test_all_violations_come_in_the_order_of_the_table() -> None:
    assert violations_of(
        unknown_fields=("zeta", "alpha"),
        q="a" * 300,
        source_ids=("A B", "ok", "C D") + ("e",) * 49,
        limit="0",
        offset="x",
    ) == [
        ("zeta", "unknown_field"),
        ("alpha", "unknown_field"),
        ("q", "range"),
        ("source_ids[0]", "format"),
        ("source_ids[2]", "format"),
        ("source_ids", "range"),
        ("limit", "range"),
        ("offset", "type"),
    ]


def test_the_items_of_source_ids_are_reported_in_numeric_order() -> None:
    source_ids = ["ok"] * 12
    source_ids[2] = "bad one"
    source_ids[10] = "bad two"

    assert violations_of(source_ids=tuple(source_ids)) == [
        ("source_ids[2]", "format"),
        ("source_ids[10]", "format"),
    ]


def test_the_window_check_is_skipped_when_limit_or_offset_is_invalid() -> None:
    """`offset + limit` は、ともに単独で有効なときだけ検査する(S 2.4)。"""
    # `limit` が型の違反: 既定の limit(10)で窓を超えるとしても、`offset` の違反は出ない。
    assert violations_of(limit="abc", offset="9995") == [("limit", "type")]
    # `limit` が範囲の違反。
    assert violations_of(limit="0", offset="9999") == [("limit", "range")]
    assert violations_of(limit="101", offset="9999") == [("limit", "range")]
    # `offset` が違反: `offset` の違反は 1 件だけ。
    assert violations_of(limit="100", offset="-1") == [("offset", "range")]
    assert violations_of(limit="100", offset="x") == [("offset", "type")]


def test_limit_and_offset_violations_are_both_reported() -> None:
    assert violations_of(limit="0", offset="-1") == [("limit", "range"), ("offset", "range")]
    assert violations_of(limit="a", offset="b") == [("limit", "type"), ("offset", "type")]


def test_the_window_violation_comes_after_the_other_parameters_violations() -> None:
    assert violations_of(q="a" * 257, source_ids=("A B",), limit="100", offset="9950") == [
        ("q", "range"),
        ("source_ids[0]", "format"),
        ("offset", "range"),
    ]


# --- SAM-U-1: 同じパラメータで `type` と `range` が両方出ない・同じ違反が重ならない ---

LIMIT_INPUTS = (None, "5", "abc", "", "0", "101", "-1", "9" * 30, "+1")
OFFSET_INPUTS = (None, "0", "abc", "", "-1", "9990", "9999", "10000", "9" * 30, "1.5")
SOURCE_IDS_INPUTS = ((), ("a",), ("A B",), ("a",) * 51, ("A B",) * 51)
Q_INPUTS = (None, "x", "a" * 257)


def test_type_and_range_never_appear_together_for_the_same_parameter() -> None:
    """どの入力の組み合わせでも、同じ違反が重ならず、`type` と `range` は排他。"""
    checked = 0
    for limit, offset, source_ids, q in itertools.product(
        LIMIT_INPUTS, OFFSET_INPUTS, SOURCE_IDS_INPUTS, Q_INPUTS
    ):
        try:
            read(limit=limit, offset=offset, source_ids=source_ids, q=q)
        except InvalidCriteriaError as error:
            violations = [(v.field, v.reason.value) for v in error.violations]
        else:
            continue
        checked += 1

        assert len(violations) == len(set(violations)), (limit, offset, source_ids, q)
        for field in ("limit", "offset"):
            reasons = {reason for name, reason in violations if name == field}
            assert len(reasons) <= 1, (field, limit, offset)
    assert checked > 1000  # 空振りしていない


# --- 値を含まない ---


def test_the_error_and_the_violations_do_not_contain_the_input_values() -> None:
    secret = "SENTINEL-" + "x" * 300
    with pytest.raises(InvalidCriteriaError) as raised:
        read_search_criteria(
            q=secret,
            source_ids=("SENTINEL id",),
            limit=NOT_AN_INTEGER,
            offset=None,
            unknown_fields=("SENTINEL_param",),
        )

    text = f"{raised.value!s} {raised.value!r} {raised.value.violations!r}".replace(
        "SENTINEL_param", ""
    )
    assert "SENTINEL-" not in text
    assert "SENTINEL id" not in text
