"""SEP-02 の `DocumentFetchService`(SD' 4.5・5.2。SC 13.1・13.5)。

`index_status` と `content` の組み合わせの判定そのものは、`tests/search/derivation` の
`test_document_view.py` が確かめる。ここでは、その結果を 200 の値・404・503 + ERROR ログに写すことを
確かめる。
"""

import logging
from collections.abc import Sequence

import pytest

from loreley_api.common.concurrency import CATEGORY_SEARCH
from loreley_api.common.results import Failed, Ok, Result
from loreley_api.infrastructure.opensearch import StoredRecord
from loreley_api.search.base.errors import DocumentNotFoundError, SearchUnavailableError
from loreley_api.search.base.models import DocumentContent
from loreley_api.search.query.fields import FETCH_SOURCE_INCLUDES
from loreley_api.search.services.document_fetch import DocumentFetchService
from loreley_api.search.services.visible_sources import VisibleSourceResolver
from tests.fakes.in_memory_readers import (
    SEARCH_TIMEOUT,
    SEARCH_UNAVAILABLE,
    STORE_UNAVAILABLE,
    InMemoryReaders,
)
from tests.fakes.inline_runner import InlineRunner
from tests.search.factories import (
    ALL_SOURCES,
    DOCUMENT_ID,
    SENTINEL,
    fetch_criteria,
    make_search_dependencies,
)
from tests.search.services.log_checks import assert_no_extra_or_exception_info, error_records

pytestmark = pytest.mark.anyio


@pytest.fixture
def service(readers: InMemoryReaders, inline_runner: InlineRunner) -> DocumentFetchService:
    return make_search_dependencies(readers, inline_runner).document_fetch


def seed_document(
    readers: InMemoryReaders, document_id: str = DOCUMENT_ID, **fields: object
) -> None:
    stored: dict[str, object] = {
        "source_id": "docs",
        "title": "経費精算",
        "url": "https://wiki.example.com/expense",
        "path": "/finance/expense",
        "index_status": "indexed",
        "content": "0123456789",
        "truncated": False,
    }
    stored.update(fields)
    # 値が `None`(`null`)のものは、欠落と同じ「なし」として読まれる(S 2.6)。
    readers.put_document(document_id, **stored)


class RecordingDocumentsReader:
    """`get` の引数を残す。偽の Reader は `fields` で射影するので、渡した項目そのものは見えない。"""

    def __init__(self, result: Result[StoredRecord | None]) -> None:
        self._result = result
        self.get_arguments: list[tuple[str, Sequence[str]]] = []

    def get(self, document_id: str, fields: Sequence[str]) -> Result[StoredRecord | None]:
        self.get_arguments.append((document_id, fields))
        return self._result


# --- 正常系 ---


async def test_a_document_is_returned_with_the_first_range_of_the_content(
    readers: InMemoryReaders, service: DocumentFetchService
) -> None:
    seed_document(readers)

    content = await service.fetch(fetch_criteria(), ALL_SOURCES)

    assert content == DocumentContent(
        document_id=DOCUMENT_ID,
        source_id="docs",
        title="経費精算",
        url="https://wiki.example.com/expense",
        path="/finance/expense",
        index_status="indexed",
        content="0123456789",
        offset=0,
        length=10,
        total_length=10,
        next_offset=None,
        truncated=False,
    )


async def test_the_range_and_the_next_offset_follow_the_criteria(
    readers: InMemoryReaders, service: DocumentFetchService
) -> None:
    seed_document(readers, content="0123456789", truncated=True)

    content = await service.fetch(fetch_criteria(offset=2, max_length=4), ALL_SOURCES)

    assert (content.content, content.offset, content.length) == ("2345", 2, 4)
    assert (content.total_length, content.next_offset, content.truncated) == (10, 6, True)


async def test_an_offset_beyond_the_content_is_an_empty_range(
    readers: InMemoryReaders, service: DocumentFetchService
) -> None:
    seed_document(readers)

    content = await service.fetch(fetch_criteria(offset=500), ALL_SOURCES)

    assert (content.content, content.length, content.total_length) == ("", 0, 10)
    assert content.next_offset is None


async def test_an_extract_failed_document_has_no_content(
    readers: InMemoryReaders, service: DocumentFetchService, caplog: pytest.LogCaptureFixture
) -> None:
    seed_document(readers, index_status="extract_failed", content=None)

    with caplog.at_level(logging.DEBUG):
        content = await service.fetch(fetch_criteria(offset=3), ALL_SOURCES)

    assert (content.content, content.length, content.total_length, content.next_offset) == (
        None,
        0,
        None,
        None,
    )
    assert (content.index_status, content.offset) == ("extract_failed", 3)
    assert error_records(caplog) == []


async def test_an_unknown_index_status_with_a_content_is_sliced_and_returned_as_it_is(
    readers: InMemoryReaders, service: DocumentFetchService
) -> None:
    seed_document(readers, index_status="reindexing")

    content = await service.fetch(fetch_criteria(max_length=3), ALL_SOURCES)

    assert (content.index_status, content.content, content.total_length) == (
        "reindexing",
        "012",
        10,
    )


# --- 読み取りの経路 ---


async def test_the_read_is_one_get_of_the_document_id_with_the_fetch_fields(
    inline_runner: InlineRunner,
) -> None:
    reader = RecordingDocumentsReader(Ok(None))
    service = DocumentFetchService(
        documents=reader,  # type: ignore[arg-type]
        runner=inline_runner,  # type: ignore[arg-type]
        visible_sources=VisibleSourceResolver(
            sources=InMemoryReaders().sources,
            runner=inline_runner,  # type: ignore[arg-type]
        ),
    )

    with pytest.raises(DocumentNotFoundError):
        await service.fetch(fetch_criteria(), ALL_SOURCES)

    assert reader.get_arguments == [(DOCUMENT_ID, FETCH_SOURCE_INCLUDES)]
    assert inline_runner.categories == [CATEGORY_SEARCH]


# --- 404 ---


async def test_a_missing_document_is_a_not_found_error_without_the_id(
    readers: InMemoryReaders, service: DocumentFetchService, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG), pytest.raises(DocumentNotFoundError) as raised:
        await service.fetch(fetch_criteria(document_id="b" * 64), ALL_SOURCES)

    assert str(raised.value) == "the document is not found"
    assert "b" * 64 not in caplog.text


# --- 503(読み取りの失敗) ---


@pytest.mark.parametrize("failed", [SEARCH_UNAVAILABLE, SEARCH_TIMEOUT, STORE_UNAVAILABLE])
async def test_a_failed_read_is_a_search_unavailable_error(
    readers: InMemoryReaders, service: DocumentFetchService, failed: Failed
) -> None:
    readers.behavior.inject("documents.get", failed)

    with pytest.raises(SearchUnavailableError):
        await service.fetch(fetch_criteria(), ALL_SOURCES)


async def test_a_failure_of_the_document_itself_is_a_search_unavailable_error(
    readers: InMemoryReaders, service: DocumentFetchService
) -> None:
    seed_document(readers)
    readers.fail_document("documents.get", DOCUMENT_ID, SEARCH_UNAVAILABLE)

    with pytest.raises(SearchUnavailableError):
        await service.fetch(fetch_criteria(), ALL_SOURCES)


async def test_a_failure_has_a_fixed_message_without_the_document_id_or_a_cause(
    readers: InMemoryReaders, service: DocumentFetchService, caplog: pytest.LogCaptureFixture
) -> None:
    readers.behavior.inject("documents.get", SEARCH_UNAVAILABLE)

    with caplog.at_level(logging.DEBUG), pytest.raises(SearchUnavailableError) as raised:
        await service.fetch(fetch_criteria(document_id="c" * 64), ALL_SOURCES)

    assert str(raised.value) == "the data store is unavailable"
    assert raised.value.__cause__ is None
    assert "c" * 64 not in caplog.text


# --- 503(形の異常)+ ERROR ログ ---


@pytest.mark.parametrize(
    ("overrides", "unreadable_fields", "source_id"),
    [
        pytest.param({"source_id": 42}, "source_id", "-", id="source_id-type"),
        pytest.param({"index_status": None}, "index_status", "docs", id="index_status-missing"),
        pytest.param({"truncated": "false"}, "truncated", "docs", id="truncated-type"),
        pytest.param({"content": None}, "content", "docs", id="indexed-without-content"),
        pytest.param({"content": ["a", "b"]}, "content", "docs", id="indexed-content-type"),
        pytest.param(
            {"index_status": "reindexing", "content": 12345},
            "content",
            "docs",
            id="unknown-status-content-type",
        ),
        pytest.param(
            {"source_id": None, "index_status": None, "truncated": None, "content": None},
            "source_id,index_status,truncated",
            "-",
            id="everything-missing",
        ),
    ],
)
async def test_a_document_with_an_unreadable_value_is_a_503_and_an_error_log(
    readers: InMemoryReaders,
    service: DocumentFetchService,
    caplog: pytest.LogCaptureFixture,
    overrides: dict[str, object],
    unreadable_fields: str,
    source_id: str,
) -> None:
    seed_document(readers, **overrides)

    with caplog.at_level(logging.DEBUG), pytest.raises(SearchUnavailableError):
        await service.fetch(fetch_criteria(), ALL_SOURCES)

    records = error_records(caplog)
    assert [record.getMessage() for record in records] == [
        "search document has unreadable fields: outcome=rejected"
        f" document_id={DOCUMENT_ID} source_id={source_id} fields={unreadable_fields}"
    ]
    assert_no_extra_or_exception_info(records[0])


async def test_the_error_log_of_an_unreadable_document_has_no_value_or_text(
    readers: InMemoryReaders, service: DocumentFetchService, caplog: pytest.LogCaptureFixture
) -> None:
    seed_document(
        readers,
        source_id={"nested": SENTINEL},
        title=f"title {SENTINEL}",
        url=f"https://example.com/{SENTINEL}",
        path=f"/{SENTINEL}",
        content=f"content {SENTINEL}",
        truncated=SENTINEL,
    )

    with caplog.at_level(logging.DEBUG), pytest.raises(SearchUnavailableError) as raised:
        await service.fetch(fetch_criteria(), ALL_SOURCES)

    assert len(error_records(caplog)) == 1
    assert SENTINEL not in caplog.text
    assert SENTINEL not in str(raised.value)
