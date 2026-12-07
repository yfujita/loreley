"""検索ヒット・取得結果のドメインの型への変換(SC 7.1。S 2.6・4.2)。

`_source` の欠落と `null` は同じ「なし」で、`url`・`path`・`summary`・`source_updated_at` は
`None`、`title` は `""` に揃える。`url`・`path`・`summary` の空文字も「持たない」ので `None` に
揃える(S 2.6。`title` の空文字は契約上ありうるので、そのまま)。
契約で非 null の項目が読めない(キーなし・型違い)ときは、読めなかった項目名を持つ
`UnreadableRecord` を返す(値は持たない)。一覧は、その行を除外する。
SEP-02 は、形の異常として `services` が 503 にする。
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from loreley_api.search.base.models import (
    DocumentContent,
    HighlightMarks,
    SearchHit,
    UnreadableRecord,
)
from loreley_api.search.derivation.digest import digest_of
from loreley_api.search.derivation.slice import slice_content
from loreley_api.search.derivation.values import (
    read_bool,
    read_instant_text,
    read_non_empty_str,
    read_str,
)

INDEX_STATUS_INDEXED = "indexed"
INDEX_STATUS_EXTRACT_FAILED = "extract_failed"


def read_search_hit(
    document_id: str,
    source: Mapping[str, object],
    *,
    highlight: Sequence[str],
    marks: HighlightMarks,
    score: float | None,
) -> SearchHit | UnreadableRecord:
    """SEP-01 の 1 行。`index_status` の未知の文字列は除外せず、そのまま返す(S 2.6)。"""
    source_id = read_str(source.get("source_id"))
    index_status = read_str(source.get("index_status"))
    if source_id is None or index_status is None:
        unreadable_names = tuple(
            name
            for name, value in (("source_id", source_id), ("index_status", index_status))
            if value is None
        )
        return UnreadableRecord(document_id, source_id, unreadable_names)
    return SearchHit(
        document_id=document_id,
        source_id=source_id,
        title=read_str(source.get("title")) or "",
        digest=digest_of(highlight, marks),
        summary=read_non_empty_str(source.get("summary")),
        url=read_non_empty_str(source.get("url")),
        path=read_non_empty_str(source.get("path")),
        index_status=index_status,
        source_updated_at=read_instant_text(source.get("source_updated_at")),
        score=score,
    )


@dataclass(frozen=True)
class _ContentRange:
    # 本文を持たないときは、`text=None`・`length=0`・`total_length=None`・`next_offset=None`。
    text: str | None
    length: int
    total_length: int | None
    next_offset: int | None


_NO_CONTENT = _ContentRange(text=None, length=0, total_length=None, next_offset=None)


def read_document_content(
    document_id: str, source: Mapping[str, object], *, offset: int, max_length: int
) -> DocumentContent | UnreadableRecord:
    """SEP-02。`index_status` と `content` の組み合わせは S 4.2 の表のとおり。"""
    source_id = read_str(source.get("source_id"))
    index_status = read_str(source.get("index_status"))
    truncated = read_bool(source.get("truncated"))
    # `index_status` が読めないときは、本文を持つかどうかを判断できないので `content` を判定しない。
    content_range = (
        _read_content_range(index_status, source.get("content"), offset, max_length)
        if index_status is not None
        else None
    )
    if source_id is None or index_status is None or truncated is None or content_range is None:
        unreadable_names = tuple(
            name
            for name, is_readable in (
                ("source_id", source_id is not None),
                ("index_status", index_status is not None),
                ("truncated", truncated is not None),
                ("content", content_range is not None or index_status is None),
            )
            if not is_readable
        )
        return UnreadableRecord(document_id, source_id, unreadable_names)
    return DocumentContent(
        document_id=document_id,
        source_id=source_id,
        title=read_str(source.get("title")) or "",
        url=read_non_empty_str(source.get("url")),
        path=read_non_empty_str(source.get("path")),
        index_status=index_status,
        content=content_range.text,
        offset=offset,
        length=content_range.length,
        total_length=content_range.total_length,
        next_offset=content_range.next_offset,
        truncated=truncated,
    )


def _read_content_range(
    index_status: str, content: object, offset: int, max_length: int
) -> _ContentRange | None:
    """S 4.2 の表。形の異常(読めない)なら `None`。"""
    if index_status == INDEX_STATUS_EXTRACT_FAILED:
        # 索引に `content` があっても返さない(Indexer は書かない。`null` に揃える)。
        return _NO_CONTENT
    if isinstance(content, str):
        sliced = slice_content(content, offset, max_length)
        return _ContentRange(
            text=sliced.text,
            length=sliced.length,
            total_length=sliced.total_length,
            next_offset=sliced.next_offset,
        )
    # 未知の `index_status` で本文がない(欠落・`null`)ときは、本文を持たない形にする。
    # `indexed` で本文がない、または本文が文字列でないときは形の異常。
    if content is None and index_status != INDEX_STATUS_INDEXED:
        return _NO_CONTENT
    return None
