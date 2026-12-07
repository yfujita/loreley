"""本文の範囲の切り出し(SEP-02。SC 6.2)。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ContentSlice:
    text: str
    length: int
    total_length: int
    next_offset: int | None


def slice_content(content: str, offset: int, max_length: int) -> ContentSlice:
    """`content[offset : offset + max_length]` を、コードポイント単位で切り出す(S 4.3)。

    書記素は考慮しない(結合文字・絵文字の列の途中で切れうる)。`offset` が本文の長さ以上
    (本文が空を含む)でも例外にならず、空の `text`・`next_offset=None` になる(Python の
    スライスは範囲外の指定を許す)。
    """
    if offset < 0 or max_length < 1:
        raise ValueError("offset must not be negative and max_length must be positive")
    total_length = len(content)
    text = content[offset : offset + max_length]
    end = offset + len(text)
    return ContentSlice(
        text=text,
        length=len(text),
        total_length=total_length,
        next_offset=end if end < total_length else None,
    )
