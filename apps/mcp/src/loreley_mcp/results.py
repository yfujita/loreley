"""Tool の応答の型、制御文字などの置換、応答の上限と `next_offset`(M 3・4 章)。

返す項目は `search_api` の応答の型が宣言するものに、ここで足す位置の項目を加えたものだけ。
"""

import json
import re
from collections.abc import Callable, Sequence

from pydantic import BaseModel

from loreley_mcp.search_api import DocumentContent, SearchItem, SearchPage, SourceItem, SourceList

MAX_RESULT_WEIGHT = 16_000
# Search API が検索結果をたどれる件数の上限(S 3.4)。
MAX_RESULT_WINDOW = 10_000
# 基本多言語面の外の文字は 1 文字あたりのトークンが多いので、重くする(M 3 章)。
SUPPLEMENTARY_WEIGHT = 4

# タブ・改行・復帰を除く制御文字、双方向の制御、Unicode タグ(M 4.3)。
_UNSAFE_CHARS = re.compile(
    "[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\U000e0000-\U000e007f]"
)
# 1 文字に置き換えるので、`offset`・`length` はずれない。
_REPLACEMENT_CHAR = "\ufffd"


# クラスの docstring は outputSchema に載るので、書かない。
class SearchDocumentsResult(BaseModel):
    items: list[SearchItem]
    total: int
    limit: int
    offset: int
    next_offset: int | None
    size_limited: bool


class ListSourcesResult(BaseModel):
    items: list[SourceItem]
    total: int
    offset: int
    next_offset: int | None
    size_limited: bool


class DocumentTooLargeError(Exception):
    def __init__(self, *, fits_with_shorter_content: bool) -> None:
        super().__init__("the document result is too large")
        self.fits_with_shorter_content = fits_with_shorter_content


class ItemTooLargeError(Exception):
    """一覧の先頭の 1 件だけで上限を超える。"""

    def __init__(self, offset: int) -> None:
        super().__init__("a single item is too large")
        self.offset = offset


def build_search_result(page: SearchPage) -> SearchDocumentsResult:
    page = _sanitized(page)
    following = page.offset + page.limit
    next_offset = following if following < min(page.total, MAX_RESULT_WINDOW) else None

    def build(
        items: list[SearchItem], next_offset: int | None, size_limited: bool
    ) -> SearchDocumentsResult:
        return SearchDocumentsResult(
            items=items,
            total=page.total,
            limit=page.limit,
            offset=page.offset,
            next_offset=next_offset,
            size_limited=size_limited,
        )

    return _fit_items(page.items, page.offset, next_offset, build)


def build_list_sources_result(sources: SourceList, *, offset: int) -> ListSourcesResult:
    all_items = _sanitized(sources).items
    total = len(all_items)

    def build(
        items: list[SourceItem], next_offset: int | None, size_limited: bool
    ) -> ListSourcesResult:
        return ListSourcesResult(
            items=items,
            total=total,
            offset=offset,
            next_offset=next_offset,
            size_limited=size_limited,
        )

    # `offset` から後ろを全件返すので、件数を減らさない限り続きはない。
    return _fit_items(all_items[offset:], offset, None, build)


def build_document_result(document: DocumentContent) -> DocumentContent:
    """上限を超える本文は、黙って切らずに `DocumentTooLargeError` にする。"""
    result = _sanitized(document)
    if _fits(result):
        return result
    # `max_length` を下げれば解消するかは、本文を最小の 1 文字にして確かめる(M 3 章)。
    shortest_content = None if result.content is None else result.content[:1]
    shortest = result.model_copy(update={"content": shortest_content})
    raise DocumentTooLargeError(fits_with_shorter_content=_fits(shortest))


def _fit_items[ItemT, ResultT: (SearchDocumentsResult, ListSourcesResult)](
    items: Sequence[ItemT],
    offset: int,
    next_offset: int | None,
    build: Callable[[list[ItemT], int | None, bool], ResultT],
) -> ResultT:
    """全件が収まらなければ、収まる件数だけを先頭から返す。"""
    complete = build(list(items), next_offset, False)
    if _fits(complete):
        return complete

    largest_fitting: ResultT | None = None
    for count in range(1, len(items)):
        candidate = build(list(items[:count]), offset + count, True)
        if not _fits(candidate):
            break
        largest_fitting = candidate
    if largest_fitting is None:
        raise ItemTooLargeError(offset)
    return largest_fitting


def to_compact_json(result: BaseModel) -> str:
    """応答の大きさを数える基準の表現(M 3 章)。"""
    return json.dumps(result.model_dump(mode="json"), ensure_ascii=False, separators=(",", ":"))


def _fits(result: BaseModel) -> bool:
    text = to_compact_json(result)
    num_supplementary = sum(ord(char) > 0xFFFF for char in text)
    return len(text) + num_supplementary * (SUPPLEMENTARY_WEIGHT - 1) <= MAX_RESULT_WEIGHT


def _sanitized[ModelT: BaseModel](model: ModelT) -> ModelT:
    return type(model).model_validate(_replace_unsafe_chars(model.model_dump()))


def _replace_unsafe_chars(value: object) -> object:
    if isinstance(value, str):
        return _UNSAFE_CHARS.sub(_REPLACEMENT_CHAR, value)
    if isinstance(value, list):
        return [_replace_unsafe_chars(item) for item in value]
    if isinstance(value, dict):
        return {key: _replace_unsafe_chars(item) for key, item in value.items()}
    return value
