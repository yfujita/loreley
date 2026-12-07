"""Search のテストが共有する、ドメインの型・依存の作成(既定値つき)。"""

from loreley_api.common.concurrency import BlockingRunner
from loreley_api.search.base.models import FetchCriteria, SearchCriteria
from loreley_api.search.dependencies import (
    SearchDependencies,
    SearchReaders,
    build_search_dependencies,
)
from tests.fakes.in_memory_readers import InMemoryReaders
from tests.fakes.inline_runner import InlineRunner

# 64 桁の小文字 16 進(S 2.4)。
DOCUMENT_ID = "a" * 64

# 読めなかった値・`q`・本文に仕込んで、ログ・例外に出ないことを確かめる標識。
SENTINEL = "SENTINEL-SEARCH-VALUE"


def search_criteria(
    *,
    keyword: str | None = None,
    source_ids: tuple[str, ...] = (),
    limit: int = 10,
    offset: int = 0,
) -> SearchCriteria:
    return SearchCriteria(keyword=keyword, source_ids=source_ids, limit=limit, offset=offset)


def fetch_criteria(
    *, document_id: str = DOCUMENT_ID, offset: int = 0, max_length: int = 10_000
) -> FetchCriteria:
    return FetchCriteria(document_id=document_id, offset=offset, max_length=max_length)


def make_search_readers(readers: InMemoryReaders) -> SearchReaders:
    return SearchReaders(
        documents=readers.documents,
        sources=readers.sources,
        jobs=readers.jobs,
        search_index=readers.search_index,
    )


def make_search_dependencies(
    readers: InMemoryReaders, runner: InlineRunner | BlockingRunner
) -> SearchDependencies:
    """偽物の Reader と `InlineRunner`で組む(スレッドなし。実物は `tests/common/` が確かめる)。"""
    return build_search_dependencies(
        runner,  # type: ignore[arg-type]
        make_search_readers(readers),
    )
