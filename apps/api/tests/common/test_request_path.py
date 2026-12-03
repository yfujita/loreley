import pytest

from loreley_api.common.request_path import is_relayable_path


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/_cat/indices?v",
        "/_search?q=a:b",
        "/あ",
        "/ ",  # 空白(U+0020)は制御文字ではない(送信時に `%20` になる)
        "/a b",
        "/\u0080",  # C1 の制御文字は、条件に含めない(U+0000〜U+001F・U+007F だけ)
        "/\\@host/x",  # `/` で始まれば、バックスラッシュ・`@` を含んでよい(送り先は変わらない)
        "/@host/x",
        "/%40host",
        "/a//b",  # 先頭だけが `//` を禁じられる
        "/" + "a" * 10_000,
    ],
)
def test_a_path_starting_with_one_slash_without_control_characters_is_relayable(
    path: str,
) -> None:
    assert is_relayable_path(path)


@pytest.mark.parametrize(
    "path",
    [
        "",
        "a",
        "index-a/_search",
        " /x",
        "@evil.example/",
        "http://evil.example/",
        "//",
        "//evil.example/x",
        "///",
        "\\x",
    ],
)
def test_a_path_that_does_not_start_with_exactly_one_slash_is_not_relayable(path: str) -> None:
    assert not is_relayable_path(path)


@pytest.mark.parametrize("control", ["\x00", "\x09", "\x0a", "\x0d", "\x1f", "\x7f"])
@pytest.mark.parametrize("position", ["start", "middle", "end"])
def test_a_control_character_anywhere_in_the_path_is_not_relayable(
    control: str, position: str
) -> None:
    path = {"start": f"/{control}x", "middle": f"/a{control}b", "end": f"/x{control}"}[position]

    assert not is_relayable_path(path)


def test_a_trailing_newline_is_not_relayable() -> None:
    """正規表現の `$` は末尾の改行の前にも一致するが、全体の一致(`fullmatch`)なので通さない。"""
    assert not is_relayable_path("/x\n")
