"""SEP-03 の `SourceListService`(SD' 4.5・5.3。SC 13.1・13.5)。

偽の Reader は、検索(`sources.list_all`・`jobs.latest_by_source`・`search_index.count_by_source`)を
`refresh_search()` の時点の状態から読む。
"""

import dataclasses
import logging

import pytest

from loreley_api.common.concurrency import CATEGORY_SEARCH
from loreley_api.common.results import Failed, Ok
from loreley_api.infrastructure.opensearch import StoredRecord
from loreley_api.search.base.errors import SearchUnavailableError
from loreley_api.search.base.models import LastCrawl, SourceSummary
from loreley_api.search.services.source_list import SourceListService
from tests.admin.factories import at, seed_job
from tests.fakes.in_memory_readers import (
    SEARCH_UNAVAILABLE,
    STORE_TIMEOUT,
    STORE_UNAVAILABLE,
    InMemoryReaders,
)
from tests.fakes.inline_runner import InlineRunner
from tests.search.factories import ALL_SOURCES, SENTINEL, make_search_dependencies
from tests.search.services.log_checks import assert_no_extra_or_exception_info, error_records

pytestmark = pytest.mark.anyio

LIST_ALL = "sources.list_all"
LATEST_BY_SOURCE = "jobs.latest_by_source"
COUNT_BY_SOURCE = "search_index.count_by_source"


@pytest.fixture
def service(readers: InMemoryReaders, inline_runner: InlineRunner) -> SourceListService:
    return make_search_dependencies(readers, inline_runner).source_list


def seed_source(readers: InMemoryReaders, source_id: str, **fields: object) -> None:
    stored: dict[str, object] = {
        "connector_type": "file_system",
        "connector_config": {"root": "/data/documents"},
        "description": f"description of {source_id}",
        "ttl": 2_592_000,
        "ratio_threshold": 0.2,
        "min_delete_count": 10,
        "schedule_cron": "0 3 * * *",
        "status": "active",
        "updated_at": at(-3600),
    }
    stored.update(fields)
    readers.put_source(source_id, **stored)


def seed_documents(readers: InMemoryReaders, source_id: str, count: int) -> None:
    for number in range(count):
        readers.put_document(
            f"{source_id}-doc-{number}", source_id=source_id, index_status="indexed"
        )


def operations(readers: InMemoryReaders) -> list[str]:
    return [call.operation for call in readers.behavior.calls]


async def list_sources(
    readers: InMemoryReaders, service: SourceListService
) -> tuple[SourceSummary, ...]:
    readers.refresh_search()
    return await service.list_sources(ALL_SOURCES)


# --- 正常系 ---


async def test_a_row_has_the_source_the_latest_crawl_the_last_completion_and_the_document_count(
    readers: InMemoryReaders, service: SourceListService
) -> None:
    seed_source(readers, "docs", description="社内ドキュメント")
    seed_job(
        readers,
        "job-old",
        "docs",
        status="succeeded",
        queued_at=-200,
        started_at=at(-199),
        finished_at=at(-190),
    )
    seed_job(
        readers,
        "job-new",
        "docs",
        status="failed",
        queued_at=-100,
        started_at=at(-99),
        finished_at=at(-90),
    )
    seed_documents(readers, "docs", 3)

    assert await list_sources(readers, service) == (
        SourceSummary(
            source_id="docs",
            connector_type="file_system",
            description="社内ドキュメント",
            status="active",
            document_count=3,
            # 最新の `crawl` は失敗だが、`last_completed_at` は成功したジョブの `finished_at`。
            last_crawl=LastCrawl(status="failed", started_at=at(-99), finished_at=at(-90)),
            last_completed_at=at(-190),
        ),
    )


async def test_a_source_that_never_ran_has_no_crawl_and_a_zero_count(
    readers: InMemoryReaders, service: SourceListService
) -> None:
    seed_source(readers, "docs", description=None)

    [row] = await list_sources(readers, service)

    assert (row.last_crawl, row.last_completed_at, row.document_count) == (None, None, 0)
    assert row.description is None


async def test_rows_are_in_source_id_order_whatever_order_the_reader_returns(
    readers: InMemoryReaders, service: SourceListService
) -> None:
    unordered = tuple(
        StoredRecord(source_id, {"connector_type": "file_system", "status": "active"})
        for source_id in ("wiki", "docs", "files")
    )
    readers.behavior.inject(LIST_ALL, Ok(unordered))

    rows = await list_sources(readers, service)

    assert [row.source_id for row in rows] == ["docs", "files", "wiki"]


async def test_a_deleting_source_and_unknown_strings_are_returned_as_they_are(
    readers: InMemoryReaders, service: SourceListService, caplog: pytest.LogCaptureFixture
) -> None:
    seed_source(readers, "a-deleting", status="deleting")
    seed_source(readers, "b-future", status="archived", connector_type="future_connector")

    with caplog.at_level(logging.DEBUG):
        rows = await list_sources(readers, service)

    assert [(row.source_id, row.status, row.connector_type) for row in rows] == [
        ("a-deleting", "deleting", "file_system"),
        ("b-future", "archived", "future_connector"),
    ]
    assert error_records(caplog) == []


async def test_the_last_crawl_status_is_the_stored_one_even_for_an_expired_lease(
    readers: InMemoryReaders, service: SourceListService
) -> None:
    seed_source(readers, "docs")
    seed_job(
        readers,
        "job-1",
        "docs",
        status="running",
        queued_at=-100,
        started_at=at(-99),
        finished_at=None,
    )
    readers.put_lock("docs", job_id="job-1", lease_expires_at=at(-3600))

    [row] = await list_sources(readers, service)

    assert row.last_crawl == LastCrawl(status="running", started_at=at(-99), finished_at=None)


async def test_a_row_has_only_the_fields_of_the_response_and_not_the_settings(
    readers: InMemoryReaders, service: SourceListService
) -> None:
    seed_source(readers, "docs", schedule_cron=f"0 3 * * * {SENTINEL}", config_note=SENTINEL)

    [row] = await list_sources(readers, service)

    assert {field.name for field in dataclasses.fields(row)} == {
        "source_id",
        "connector_type",
        "description",
        "status",
        "document_count",
        "last_crawl",
        "last_completed_at",
    }
    assert SENTINEL not in repr(row)


# --- 読み取りの経路 ---


async def test_the_three_reads_are_serial_in_the_search_category_with_the_listed_ids(
    readers: InMemoryReaders, service: SourceListService, inline_runner: InlineRunner
) -> None:
    for source_id in ("wiki", "docs"):
        seed_source(readers, source_id)

    await list_sources(readers, service)

    assert [(call.operation, call.key) for call in readers.behavior.calls] == [
        (LIST_ALL, None),
        (LATEST_BY_SOURCE, "docs,wiki"),
        (COUNT_BY_SOURCE, "docs,wiki"),
    ]
    assert inline_runner.categories == [CATEGORY_SEARCH] * 3
    # 並行実行(期限つき)は使わない(SD' 4.5)。
    assert inline_runner.run_all_deadlines == []


async def test_without_sources_nothing_else_is_read(
    readers: InMemoryReaders, service: SourceListService
) -> None:
    assert await list_sources(readers, service) == ()

    assert operations(readers) == [LIST_ALL]


# --- 失敗(最初の失敗で打ち切り、全体を失敗にする) ---


@pytest.mark.parametrize("failed", [STORE_UNAVAILABLE, STORE_TIMEOUT])
async def test_a_failed_source_list_is_a_search_unavailable_error_and_nothing_else_is_read(
    readers: InMemoryReaders, service: SourceListService, failed: Failed
) -> None:
    seed_source(readers, "docs")
    readers.behavior.inject(LIST_ALL, failed)

    with pytest.raises(SearchUnavailableError):
        await list_sources(readers, service)

    assert operations(readers) == [LIST_ALL]


async def test_a_failed_job_search_stops_before_the_count(
    readers: InMemoryReaders, service: SourceListService
) -> None:
    seed_source(readers, "docs")
    readers.behavior.inject(LATEST_BY_SOURCE, STORE_UNAVAILABLE)

    with pytest.raises(SearchUnavailableError):
        await list_sources(readers, service)

    assert operations(readers) == [LIST_ALL, LATEST_BY_SOURCE]


async def test_a_failed_count_is_a_search_unavailable_error_without_a_partial_result(
    readers: InMemoryReaders, service: SourceListService
) -> None:
    seed_source(readers, "docs")
    readers.behavior.inject(COUNT_BY_SOURCE, SEARCH_UNAVAILABLE)

    with pytest.raises(SearchUnavailableError):
        await list_sources(readers, service)

    assert operations(readers) == [LIST_ALL, LATEST_BY_SOURCE, COUNT_BY_SOURCE]


async def test_a_failure_has_a_fixed_message_and_the_logs_have_no_values(
    readers: InMemoryReaders, service: SourceListService, caplog: pytest.LogCaptureFixture
) -> None:
    seed_source(readers, SENTINEL.lower(), description=SENTINEL)
    readers.behavior.inject(COUNT_BY_SOURCE, SEARCH_UNAVAILABLE)

    with caplog.at_level(logging.DEBUG), pytest.raises(SearchUnavailableError) as raised:
        await list_sources(readers, service)

    assert str(raised.value) == "the data store is unavailable"
    assert raised.value.__cause__ is None
    assert SENTINEL not in caplog.text
    assert SENTINEL.lower() not in caplog.text


# --- 契約で非 null の項目が読めない行 ---


@pytest.mark.parametrize(
    ("overrides", "unreadable_fields"),
    [
        pytest.param({"connector_type": None}, "connector_type", id="connector_type-null"),
        pytest.param({"connector_type": 7}, "connector_type", id="connector_type-type"),
        pytest.param({"status": None}, "status", id="status-null"),
        pytest.param({"status": ["active"]}, "status", id="status-type"),
        pytest.param(
            {"connector_type": 1, "status": 2}, "connector_type,status", id="both-unreadable"
        ),
    ],
)
async def test_a_row_with_an_unreadable_value_is_dropped_with_an_error_log_and_the_others_stay(
    readers: InMemoryReaders,
    service: SourceListService,
    caplog: pytest.LogCaptureFixture,
    overrides: dict[str, object],
    unreadable_fields: str,
) -> None:
    seed_source(readers, "a-good")
    seed_source(readers, "b-bad", **overrides)
    seed_source(readers, "c-good")

    with caplog.at_level(logging.DEBUG):
        rows = await list_sources(readers, service)

    assert [row.source_id for row in rows] == ["a-good", "c-good"]
    records = error_records(caplog)
    assert [record.getMessage() for record in records] == [
        "search source has unreadable fields: outcome=excluded"
        f" source_id=b-bad fields={unreadable_fields}"
    ]
    assert_no_extra_or_exception_info(records[0])


async def test_an_unreadable_row_is_still_part_of_the_reads_and_its_log_has_no_values(
    readers: InMemoryReaders, service: SourceListService, caplog: pytest.LogCaptureFixture
) -> None:
    seed_source(
        readers,
        "bad",
        connector_type={"nested": SENTINEL},
        status=SENTINEL.split("-")[:1],
        description=SENTINEL,
        schedule_cron=SENTINEL,
    )

    with caplog.at_level(logging.DEBUG):
        rows = await list_sources(readers, service)

    assert rows == ()
    assert len(error_records(caplog)) == 1
    assert SENTINEL not in caplog.text
    assert [call.key for call in readers.behavior.calls_of(LATEST_BY_SOURCE)] == ["bad"]
