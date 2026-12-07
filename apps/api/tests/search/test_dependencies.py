"""`SearchDependencies` の組み立て(SD' 4.2)。"""

import dataclasses
import inspect

import pytest

from loreley_api.common.concurrency import CATEGORY_SEARCH
from loreley_api.search.dependencies import (
    SearchDependencies,
    SearchReaders,
    build_search_dependencies,
)
from loreley_api.search.services.document_fetch import DocumentFetchService
from loreley_api.search.services.document_search import DocumentSearchService
from loreley_api.search.services.source_list import SourceListService
from tests.fakes.in_memory_readers import InMemoryReaders
from tests.fakes.inline_runner import InlineRunner
from tests.search.factories import (
    DOCUMENT_ID,
    fetch_criteria,
    make_search_dependencies,
    make_search_readers,
    search_criteria,
)

pytestmark = pytest.mark.anyio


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


def test_the_builder_takes_the_runner_and_the_readers_and_no_clock() -> None:
    parameters = inspect.signature(build_search_dependencies).parameters

    assert list(parameters) == ["runner", "readers"]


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

    await deps.document_search.search(search_criteria())
    await deps.document_fetch.fetch(fetch_criteria())
    await deps.source_list.list_sources()

    assert [call.operation for call in readers.behavior.calls] == [
        "documents.search",
        "documents.get",
        "sources.list_all",
        "jobs.latest_by_source",
        "search_index.count_by_source",
    ]
    assert inline_runner.categories == [CATEGORY_SEARCH] * 5
