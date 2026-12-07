"""読めない値の扱い(SC 7.1)。

Crawler・Indexer が書いた値は、型が違えば「読めない値」。ここの関数は、読めたら値を、読めなければ
`None` を返す(例外は出さない)。`_source` の欠落と `null` は、どちらも `None` で同じ「なし」。
"""

from collections.abc import Container

from loreley_api.common.timestamps import format_instant, parse_instant


def read_str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def read_non_empty_str(value: object) -> str | None:
    """空文字は「持たない」ものとして `None` に揃える(S 2.6 の `summary`・`url`・`path`)。

    空白だけの文字列は変えない(空ではないため)。
    """
    return value if isinstance(value, str) and value != "" else None


def read_bool(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def read_instant_text(value: object) -> str | None:
    """タイムゾーン付きの ISO 8601 だけを、UTC ミリ秒の文字列にする(A 5.1)。読めなければ `None`。"""
    if not isinstance(value, str):
        return None
    try:
        return format_instant(parse_instant(value))
    except ValueError:
        return None


def read_choice(value: object, choices: Container[str]) -> str | None:
    """`choices` のどれかの値ならそのまま。許される値にない値は、読めない値として `None`。"""
    return value if isinstance(value, str) and value in choices else None
