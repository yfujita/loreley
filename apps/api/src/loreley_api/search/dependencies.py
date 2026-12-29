"""search の依存(組み立て済みのサービス)の入れ物と、その組み立て(SD' 4.2)。

`main.py` が、Reader と `BlockingRunner` から `build_search_dependencies` で作り、
`create_search_app` に渡す。時計は受け取らない: Search の導出は保存された日時の整形だけで、
現在時刻を使わない(`stalled` の導出をしない。S 5.2)。
"""

from collections.abc import Callable
from dataclasses import dataclass

from loreley_api.common.concurrency import BlockingRunner
from loreley_api.infrastructure.opensearch import (
    DocumentsReader,
    JobsReader,
    SearchIndexReader,
    SourcesReader,
)
from loreley_api.search.base.models import HighlightMarks
from loreley_api.search.services.document_fetch import DocumentFetchService
from loreley_api.search.services.document_search import DocumentSearchService
from loreley_api.search.services.highlight_marks import new_highlight_marks
from loreley_api.search.services.source_list import SourceListService
from loreley_api.search.services.visible_sources import VisibleSourceResolver


@dataclass(frozen=True)
class SearchReaders:
    """`main.py` が作る OpenSearch の Reader(Protocol)。`sources` ほかは Admin と同じ実装を結ぶ。"""

    documents: DocumentsReader
    sources: SourcesReader
    jobs: JobsReader
    search_index: SearchIndexReader


@dataclass(frozen=True)
class SearchDependencies:
    document_search: DocumentSearchService
    document_fetch: DocumentFetchService
    source_list: SourceListService


def build_search_dependencies(
    runner: BlockingRunner,
    readers: SearchReaders,
    *,
    new_marks: Callable[[], HighlightMarks] = new_highlight_marks,
) -> SearchDependencies:
    """`new_marks` は、検索 1 回ごとのハイライトの目印を作る関数。`main.py` は渡さない(本番は
    乱数を使う本物)。テストは固定の目印を返す関数を渡して、本文と `digest` の目印を確かめる。"""
    visible_sources = VisibleSourceResolver(sources=readers.sources, runner=runner)
    return SearchDependencies(
        document_search=DocumentSearchService(
            documents=readers.documents,
            runner=runner,
            new_marks=new_marks,
            visible_sources=visible_sources,
        ),
        document_fetch=DocumentFetchService(
            documents=readers.documents, runner=runner, visible_sources=visible_sources
        ),
        source_list=SourceListService(
            sources=readers.sources,
            jobs=readers.jobs,
            search_index=readers.search_index,
            runner=runner,
            visible_sources=visible_sources,
        ),
    )
