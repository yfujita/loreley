"""`digest`(SC 5.4)。"""

from loreley_api.search.derivation.digest import digest_of


def test_the_fragments_are_returned_as_they_are() -> None:
    fragments = [
        "経費精算の手順は、申請書の作成から始まる。",
        "経費精算は、月末の締め日までに申請する。",
    ]

    assert digest_of(fragments) == tuple(fragments)


def test_no_fragment_is_an_empty_digest() -> None:
    """本文がない(`extract_failed`)・当たりも先頭もない場合は `[]`。"""
    assert digest_of(()) == ()
    assert digest_of([]) == ()


def test_a_very_long_fragment_is_not_cut() -> None:
    """句読点・語区切りのない長い連続では 1 断片が約 1,500 文字になる。API 側で切らない(S 2.2)。"""
    long_fragment = "あ" * 1_507

    assert digest_of([long_fragment]) == (long_fragment,)


def test_the_number_of_fragments_is_not_limited() -> None:
    fragments = [f"断片{index}" for index in range(10)]

    assert digest_of(fragments) == tuple(fragments)


def test_the_fragments_are_not_trimmed_joined_or_deduplicated() -> None:
    fragments = [" 前後に空白 ", "", "同じ", "同じ", "\n改行\n"]

    assert digest_of(fragments) == tuple(fragments)


def test_markup_like_text_stays_as_plain_text() -> None:
    """HTML ではなくテキスト。表示側がエスケープする(S 2.2)ので、API は変換しない。"""
    fragments = ["<script>alert(1)</script>", "a &amp; b", "<em>x</em>"]

    assert digest_of(fragments) == tuple(fragments)


def test_the_result_is_a_tuple_independent_of_the_input_list() -> None:
    fragments = ["a"]
    digest = digest_of(fragments)

    fragments.append("b")

    assert digest == ("a",)
    assert isinstance(digest, tuple)
