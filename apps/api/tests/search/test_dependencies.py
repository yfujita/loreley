"""`SearchDependencies` の組み立て(SD' 4.2)。"""

import dataclasses
import inspect
import re

import pytest

from loreley_api.common.concurrency import CATEGORY_SEARCH
from loreley_api.search.dependencies import (
    SearchDependencies,
    SearchReaders,
    build_search_dependencies,
)
from loreley_api.search.services.document_fetch import DocumentFetchService
from loreley_api.search.services.document_search import DocumentSearchService
from loreley_api.search.services.highlight_marks import new_highlight_marks
from loreley_api.search.services.source_list import SourceListService
from tests.fakes.in_memory_readers import InMemoryReaders
from tests.fakes.inline_runner import InlineRunner
from tests.search.factories import (
    ALL_SOURCES,
    DOCUMENT_ID,
    HIGHLIGHT_MARKS,
    fetch_criteria,
    fixed_marks,
    make_search_dependencies,
    make_search_readers,
    search_criteria,
)

pytestmark = pytest.mark.anyio

START_PATTERN = re.compile(r"\ue000[0-9a-f]{16}")
END_PATTERN = re.compile(r"\ue001[0-9a-f]{16}")


def test_the_dependencies_are_the_three_services() -> None:
    deps = make_search_dependencies(InMemoryReaders(), InlineRunner())

    assert isinstance(deps.document_search, DocumentSearchService)
    assert isinstance(deps.document_fetch, DocumentFetchService)
    assert isinstance(deps.source_list, SourceListService)
    assert [field.name for field in dataclasses.fields(SearchDependencies)] == [
        "document_search",
        "document_fetch",
        "source_list",
    ]


def test_the_readers_are_the_four_readers_the_services_need() -> None:
    assert [field.name for field in dataclasses.fields(SearchReaders)] == [
        "documents",
        "sources",
        "jobs",
        "search_index",
    ]


@pytest.mark.parametrize("container", [SearchReaders, SearchDependencies])
def test_the_containers_are_frozen(container: type) -> None:
    assert container.__dataclass_params__.frozen  # type: ignore[attr-defined]


def test_the_builder_takes_the_runner_and_the_readers_and_the_marks_maker_and_no_clock() -> None:
    parameters = inspect.signature(build_search_dependencies).parameters

    assert list(parameters) == ["runner", "readers", "new_marks"]
    # `main.py` は目印を作る関数を渡さない(本番は乱数を使う本物)ので、省略できる必要がある。
    assert parameters["new_marks"].kind is inspect.Parameter.KEYWORD_ONLY
    assert parameters["new_marks"].default is new_highlight_marks


async def test_without_the_marks_maker_every_search_has_new_random_marks(
    readers: InMemoryReaders, inline_runner: InlineRunner
) -> None:
    deps = build_search_dependencies(
        inline_runner,  # type: ignore[arg-type]
        make_search_readers(readers),
    )

    await deps.document_search.search(search_criteria(), ALL_SOURCES)
    await deps.document_search.search(search_criteria(), ALL_SOURCES)

    first, second = readers.documents.requested_bodies
    assert START_PATTERN.fullmatch(first["highlight"]["pre_tags"][0])
    assert END_PATTERN.fullmatch(first["highlight"]["post_tags"][0])
    assert first["highlight"]["pre_tags"] != second["highlight"]["pre_tags"]


async def test_the_given_marks_maker_is_used(
    readers: InMemoryReaders, inline_runner: InlineRunner
) -> None:
    deps = build_search_dependencies(
        inline_runner,  # type: ignore[arg-type]
        make_search_readers(readers),
        new_marks=fixed_marks,
    )

    await deps.document_search.search(search_criteria(), ALL_SOURCES)

    [body] = readers.documents.requested_bodies
    assert body["highlight"]["pre_tags"] == [HIGHLIGHT_MARKS.start]
    assert body["highlight"]["post_tags"] == [HIGHLIGHT_MARKS.end]


async def test_every_service_reads_through_the_given_readers_and_the_given_runner(
    readers: InMemoryReaders, inline_runner: InlineRunner
) -> None:
    readers.put_document(
        DOCUMENT_ID, source_id="docs", index_status="indexed", content="text", truncated=False
    )
    readers.put_source("docs", connector_type="file_system")
    readers.refresh_search()
    deps = build_search_dependencies(
        inline_runner,  # type: ignore[arg-type]
        make_search_readers(readers),
    )

    await deps.document_search.search(search_criteria(), ALL_SOURCES)
    await deps.document_fetch.fetch(fetch_criteria(), ALL_SOURCES)
    await deps.source_list.list_sources(ALL_SOURCES)

    assert [call.operation for call in readers.behavior.calls] == [
        "documents.search",
        "documents.get",
        "sources.list_all",
        "jobs.latest_by_source",
        "search_index.count_by_source",
    ]
    assert inline_runner.categories == [CATEGORY_SEARCH] * 5
