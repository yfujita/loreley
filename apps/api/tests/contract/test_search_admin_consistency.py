"""Search の SEP-03 と Admin の EP-01 の一致(SC 8.3・13.2。SD' 7.1)。

同じ偽の Reader のデータを、Admin の `SourceCatalogService.list_sources`(EP-01)と Search の
`SourceListService.list_sources`(SEP-03)に通し、共通の項目が一致することを確かめる。比べるのは
`document_count`・`last_completed_at`・`last_crawl` の `status`・`started_at`・`finished_at`。
Search は導出を Admin から複製している(`search` は `admin` を import できない。SC 8.2 (a))ので、
この一致が、定義の食い違い(導出の更新漏れ)を検出する唯一の網になる。

Admin との**意図した違い**は、比較に含めず、下の「意図した違い」の節で別々に固定する(S 2.6・5.2):
- `last_crawl.stalled`(リース切れの導出)は Search にない。`status` は保存値のまま `running`。
- `status` の未知の文字列は、Admin は `null`、Search はそのまま返す。
- `connector_type`・`status` が読めない行は、Admin は `null` で返し、Search は除外する。
"""

import dataclasses
from typing import Any

import pytest

from loreley_api.admin.schemas.sources import SourceListItem
from loreley_api.admin.services.source_catalog import SourceCatalogService
from loreley_api.common.access import AllSources
from loreley_api.search.base.models import LastCrawl, SourceSummary
from loreley_api.search.services.source_list import SourceListService
from tests.admin.factories import at, make_admin_dependencies, seed_job
from tests.fakes.clock import FixedClock
from tests.fakes.in_memory_readers import InMemoryReaders
from tests.fakes.inline_runner import InlineRunner
from tests.search.factories import make_search_dependencies

pytestmark = pytest.mark.anyio

LIVE_LEASE = at(3600)
EXPIRED_LEASE = at(-3600)


def seed_source(readers: InMemoryReaders, source_id: str, **fields: Any) -> None:
    defaults: dict[str, Any] = {
        "connector_type": "file_system",
        "connector_config": {"root": "/data/documents"},
        "description": f"description of {source_id}",
        "ttl": 2_592_000,
        "ratio_threshold": 0.2,
        "min_delete_count": 10,
        "schedule_cron": None,
        "status": "active",
        "updated_at": at(-86_400),
    }
    readers.put_source(source_id, **{**defaults, **fields})


def seed_documents(readers: InMemoryReaders, source_id: str, **count_by_status: int) -> None:
    for index_status, count in count_by_status.items():
        for number in range(count):
            readers.put_document(
                f"{source_id}-{index_status}-{number}",
                source_id=source_id,
                index_status=index_status,
            )


def seed_catalog(readers: InMemoryReaders) -> None:
    """SC 8.3 のデータ。

    ジョブなし・成功・一部成功・失敗・実行中・実行待ち・`deleting`・日付が読めない、など。
    """
    seed_source(readers, "no-jobs")

    seed_source(readers, "succeeded")
    seed_job(
        readers,
        "succeeded-1",
        "succeeded",
        status="succeeded",
        queued_at=-300,
        started_at=at(-299),
        finished_at=at(-250),
    )
    seed_documents(readers, "succeeded", indexed=3)

    seed_source(readers, "partially-succeeded")
    seed_job(
        readers,
        "partial-1",
        "partially-succeeded",
        status="partially_succeeded",
        queued_at=-300,
        started_at=at(-299),
        # ミリ秒の端数がある(`last_completed_at` が秒に丸められると食い違う)。
        finished_at=at(-240.123),
    )
    seed_documents(readers, "partially-succeeded", indexed=2, extract_failed=1)

    # 最新は失敗で、最終完了は 1 つ前の成功(`last_crawl` と `last_completed_at` が別のジョブ)。
    seed_source(readers, "failed-after-success")
    seed_job(
        readers,
        "fas-old",
        "failed-after-success",
        status="succeeded",
        queued_at=-500,
        started_at=at(-499),
        finished_at=at(-450),
    )
    seed_job(
        readers,
        "fas-new",
        "failed-after-success",
        status="failed",
        queued_at=-100,
        started_at=at(-99),
        finished_at=at(-90),
    )

    # 実行中(ロックはリース内)。成功済みのジョブもあり、`last_completed_at` は成功のほう。
    seed_source(readers, "running")
    seed_job(
        readers,
        "run-old",
        "running",
        status="succeeded",
        queued_at=-500,
        started_at=at(-499),
        finished_at=at(-400),
    )
    seed_job(
        readers,
        "run-now",
        "running",
        status="running",
        queued_at=-50,
        started_at=at(-49),
        finished_at=None,
    )
    readers.put_lock("running", job_id="run-now", lease_expires_at=LIVE_LEASE)

    seed_source(readers, "queued")
    seed_job(
        readers,
        "queued-1",
        "queued",
        status="queued",
        queued_at=-10,
        started_at=None,
        finished_at=None,
    )

    seed_source(readers, "cancelled")
    seed_job(
        readers,
        "cancelled-1",
        "cancelled",
        status="cancelled",
        queued_at=-60,
        started_at=at(-59),
        finished_at=at(-55),
    )

    # 削除中。`source_delete` のジョブは `last_crawl` にならない(最新の `crawl` だけ)。
    seed_source(readers, "deleting", status="deleting")
    seed_job(
        readers,
        "deleting-crawl",
        "deleting",
        status="succeeded",
        queued_at=-300,
        started_at=at(-299),
        finished_at=at(-290),
    )
    seed_job(
        readers,
        "deleting-delete",
        "deleting",
        status="running",
        queued_at=-20,
        job_type="source_delete",
        started_at=at(-19),
        finished_at=None,
    )
    seed_documents(readers, "deleting", indexed=1)

    # 日付が読めない(文字列でない・日時でない)。`null` になり、`last_completed_at` もない。
    seed_source(readers, "unreadable-dates")
    seed_job(
        readers,
        "unreadable-1",
        "unreadable-dates",
        status="succeeded",
        queued_at=-70,
        started_at="yesterday",
        finished_at=1234,
    )

    # `+09:00` の日時は UTC ミリ秒に揃う。
    seed_source(readers, "offset-timezone")
    seed_job(
        readers,
        "offset-1",
        "offset-timezone",
        status="failed",
        queued_at=-80,
        started_at="2026-11-23T09:00:00+09:00",
        finished_at="2026-11-23T09:30:00.123+09:00",
    )

    # 保存値が列挙にない `last_crawl.status` は、両方とも `null`(読めない値)。
    seed_source(readers, "unknown-job-status")
    seed_job(
        readers,
        "unknown-job-1",
        "unknown-job-status",
        status="paused",
        queued_at=-40,
        started_at=at(-39),
        finished_at=None,
    )

    readers.refresh_search()


CATALOG_SOURCE_IDS = [
    "no-jobs",
    "succeeded",
    "partially-succeeded",
    "failed-after-success",
    "running",
    "queued",
    "cancelled",
    "deleting",
    "unreadable-dates",
    "offset-timezone",
    "unknown-job-status",
]


@pytest.fixture
def readers() -> InMemoryReaders:
    return InMemoryReaders()


@pytest.fixture
def admin_service(
    readers: InMemoryReaders, fixed_clock: FixedClock, inline_runner: InlineRunner
) -> SourceCatalogService:
    return make_admin_dependencies(readers, fixed_clock, inline_runner).source_catalog


@pytest.fixture
def search_service(readers: InMemoryReaders, inline_runner: InlineRunner) -> SourceListService:
    return make_search_dependencies(readers, inline_runner).source_list


async def admin_items(service: SourceCatalogService) -> dict[str, SourceListItem]:
    response = await service.list_sources()
    return {item.source_id: item for item in response.items}


async def search_rows(service: SourceListService) -> dict[str, SourceSummary]:
    return {row.source_id: row for row in await service.list_sources(AllSources())}


def last_crawl_of(item: SourceListItem) -> dict[str, str | None] | None:
    """Admin の `last_crawl` のうち、Search と共通の 3 項目(`stalled` などは比べない)。"""
    brief = item.last_crawl
    if brief is None:
        return None
    return {
        "status": brief.status.value if brief.status is not None else None,
        "started_at": brief.started_at,
        "finished_at": brief.finished_at,
    }


def search_last_crawl_of(row: SourceSummary) -> dict[str, str | None] | None:
    if row.last_crawl is None:
        return None
    return dataclasses.asdict(row.last_crawl)


# --- 共通の項目の一致 ---


async def test_the_catalog_covers_every_source_in_both_apis(
    readers: InMemoryReaders,
    admin_service: SourceCatalogService,
    search_service: SourceListService,
) -> None:
    seed_catalog(readers)

    assert sorted(await admin_items(admin_service)) == sorted(CATALOG_SOURCE_IDS)
    assert sorted(await search_rows(search_service)) == sorted(CATALOG_SOURCE_IDS)


@pytest.mark.parametrize("source_id", CATALOG_SOURCE_IDS)
async def test_the_document_count_the_last_completion_and_the_last_crawl_are_the_same(
    readers: InMemoryReaders,
    admin_service: SourceCatalogService,
    search_service: SourceListService,
    source_id: str,
) -> None:
    seed_catalog(readers)

    admin = (await admin_items(admin_service))[source_id]
    search = (await search_rows(search_service))[source_id]

    assert search.document_count == admin.document_count
    assert search.last_completed_at == admin.last_completed_at
    assert search_last_crawl_of(search) == last_crawl_of(admin)


async def test_the_compared_values_are_not_all_empty(
    readers: InMemoryReaders, admin_service: SourceCatalogService
) -> None:
    """一致の検査が、空の値どうしの比較に落ちていない(データが効いている)ことの確認。"""
    seed_catalog(readers)

    items = await admin_items(admin_service)

    assert items["succeeded"].document_count == 3
    assert items["partially-succeeded"].document_count == 3
    assert items["partially-succeeded"].last_completed_at == at(-240.123)
    assert items["partially-succeeded"].last_completed_at != at(-240)
    assert items["failed-after-success"].last_completed_at == at(-450)
    assert items["failed-after-success"].last_crawl is not None
    assert items["failed-after-success"].last_crawl.status.value == "failed"  # type: ignore[union-attr]
    assert items["offset-timezone"].last_crawl is not None
    assert items["offset-timezone"].last_crawl.started_at == "2026-11-23T00:00:00.000Z"
    assert items["no-jobs"].last_crawl is None
    assert items["unreadable-dates"].last_completed_at is None


# --- 意図した違い(比較から外し、別々に固定する) ---


async def test_an_expired_lease_is_stalled_in_admin_and_still_running_in_search(
    readers: InMemoryReaders,
    admin_service: SourceCatalogService,
    search_service: SourceListService,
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
    readers.put_lock("docs", job_id="job-1", lease_expires_at=EXPIRED_LEASE)
    readers.refresh_search()

    admin = (await admin_items(admin_service))["docs"]
    search = (await search_rows(search_service))["docs"]

    assert admin.last_crawl is not None
    assert admin.last_crawl.stalled is True
    assert search.last_crawl == LastCrawl(status="running", started_at=at(-99), finished_at=None)
    assert search_last_crawl_of(search) == last_crawl_of(admin)


async def test_an_unknown_status_is_null_in_admin_and_returned_as_it_is_in_search(
    readers: InMemoryReaders,
    admin_service: SourceCatalogService,
    search_service: SourceListService,
) -> None:
    seed_source(readers, "docs", status="archived")
    seed_documents(readers, "docs", indexed=2)
    readers.refresh_search()

    admin = (await admin_items(admin_service))["docs"]
    search = (await search_rows(search_service))["docs"]

    assert admin.status is None
    assert search.status == "archived"
    assert search.document_count == admin.document_count == 2


@pytest.mark.parametrize(
    ("unreadable", "admin_field"),
    [
        pytest.param({"connector_type": 7}, "connector_type", id="connector_type"),
        pytest.param({"status": ["active"]}, "status", id="status"),
    ],
)
async def test_an_unreadable_connector_type_or_status_is_null_in_admin_and_dropped_in_search(
    readers: InMemoryReaders,
    admin_service: SourceCatalogService,
    search_service: SourceListService,
    unreadable: dict[str, Any],
    admin_field: str,
) -> None:
    seed_source(readers, "a-good")
    seed_source(readers, "b-bad", **unreadable)
    readers.refresh_search()

    admin = await admin_items(admin_service)
    search = await search_rows(search_service)

    assert getattr(admin["b-bad"], admin_field) is None
    assert sorted(search) == ["a-good"]
    assert search["a-good"].document_count == admin["a-good"].document_count
