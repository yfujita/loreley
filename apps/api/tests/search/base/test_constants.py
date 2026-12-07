"""契約の数値(S 2.7)と ID の正規表現(S 2.4)。

数値の期待値は S 2.7 の表を写したもの。定数を変えるとこのテストが落ちるので、契約の変更を
意図して行うときだけ、S と合わせて更新する。
"""

import pytest

from loreley_api.infrastructure.opensearch import ports
from loreley_api.search.base import constants

# S 2.7 の表(契約)。
CONTRACT_VALUES = {
    "DEFAULT_LIMIT": 10,
    "MAX_LIMIT": 100,
    "MAX_RESULT_WINDOW": 10_000,
    "MAX_KEYWORD_LENGTH": 256,
    "MAX_SOURCE_IDS": 50,
    "DEFAULT_MAX_LENGTH": 10_000,
    "MAX_MAX_LENGTH": 100_000,
    "MAX_DIGEST_FRAGMENT_LENGTH": 300,
}


@pytest.mark.parametrize(("name", "expected"), sorted(CONTRACT_VALUES.items()))
def test_the_contract_numbers_match_the_design_table(name: str, expected: int) -> None:
    assert getattr(constants, name) == expected


def test_the_lower_bounds_are_the_ones_of_the_input_rules() -> None:
    """`limit`・`max_length` は 1 以上、`offset` は 0 以上(0・負数は `range`。S 3.1・4.1)。"""
    assert constants.MIN_LIMIT == 1
    assert constants.MIN_MAX_LENGTH == 1
    assert constants.MIN_OFFSET == 0


def test_the_largest_offset_is_the_int64_maximum() -> None:
    assert constants.MAX_OFFSET == 9_223_372_036_854_775_807
    assert constants.MAX_OFFSET == 2**63 - 1


def test_the_result_window_matches_the_infrastructure_limit() -> None:
    """窓(`offset + limit`)の上限が、OpenSearch の窓の既定とずれると、400 を防げない。"""
    assert constants.MAX_RESULT_WINDOW == ports.MAX_RESULT_WINDOW


def test_the_largest_limit_matches_the_infrastructure_page_limit() -> None:
    assert constants.MAX_LIMIT == ports.MAX_ITEMS_PER_PAGE


@pytest.mark.parametrize(
    "source_id",
    ["a", "A", "0", "docs-share", "wiki.sample", "a_b", "a" * 256, "9-._"],
)
def test_a_valid_source_id_matches(source_id: str) -> None:
    assert constants.SOURCE_ID_PATTERN.fullmatch(source_id) is not None


@pytest.mark.parametrize(
    "source_id",
    [
        "",
        "-a",
        ".a",
        "_a",
        "a" * 257,
        "a b",
        "Docs Share",
        "a,b",
        "a\n",  # 末尾の改行も不一致(全体一致)
        "\na",
        "あ",
        "\uff41",  # 全角の英数字
        "a/b",
    ],
)
def test_an_invalid_source_id_does_not_match(source_id: str) -> None:
    assert constants.SOURCE_ID_PATTERN.fullmatch(source_id) is None


@pytest.mark.parametrize("document_id", ["0" * 64, "a" * 64, "0123456789abcdef" * 4])
def test_a_valid_document_id_matches(document_id: str) -> None:
    assert constants.DOCUMENT_ID_PATTERN.fullmatch(document_id) is not None


@pytest.mark.parametrize(
    "document_id",
    [
        "",
        "ABC",
        "A" * 64,  # 大文字は違反(404 にしない)
        "a" * 63,
        "a" * 65,
        "g" * 64,
        "a" * 64 + "\n",
        "a" * 32 + " " + "a" * 31,
        "\uff10" * 64,
    ],
)
def test_an_invalid_document_id_does_not_match(document_id: str) -> None:
    assert constants.DOCUMENT_ID_PATTERN.fullmatch(document_id) is None
