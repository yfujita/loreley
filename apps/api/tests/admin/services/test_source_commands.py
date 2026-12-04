"""データソースの登録・更新・削除ジョブの起動(EP-03・04・05)のサービス。

入力の検証・単位の換算・Crawler の応答の DTO 化。EP を通した確認は `routers/` にある。
"""

from typing import Any

import pytest

from loreley_api.admin.base.errors import AdminApiError
from loreley_api.admin.schemas.sources import RegisterSourceBody, UpdateSourceBody
from loreley_api.admin.services.source_commands import SourceCommandService
from loreley_api.infrastructure.crawler_client import CrawlerRejected, CrawlerSucceeded
from tests.admin.factories import make_admin_dependencies, seed_job
from tests.admin.write_requests import (
    crawler_source_body,
    register_body,
    seed_delete_rerun_target,
    update_body,
)
from tests.fakes.clock import FixedClock
from tests.fakes.fake_crawler_client import FakeCrawlerClient
from tests.fakes.in_memory_readers import STORE_UNAVAILABLE, InMemoryReaders
from tests.fakes.inline_runner import InlineRunner

pytestmark = pytest.mark.anyio


@pytest.fixture
def service(
    readers: InMemoryReaders,
    fixed_clock: FixedClock,
    inline_runner: InlineRunner,
    crawler: FakeCrawlerClient,
) -> SourceCommandService:
    return make_admin_dependencies(
        readers, fixed_clock, inline_runner, crawler=crawler
    ).source_commands


async def test_a_registration_returns_the_status_of_the_crawler_and_the_settings_in_response_units(
    service: SourceCommandService, crawler: FakeCrawlerClient
) -> None:
    crawler.behavior.inject(
        "register_source",
        CrawlerSucceeded(200, crawler_source_body(ttl=86_400 * 7, ratio_threshold=0.125)),
    )

    written = await service.register(RegisterSourceBody.model_validate(register_body()))

    assert written.status_code == 200
    assert written.body.ttl_seconds == 86_400 * 7
    assert written.body.ttl_days == 7
    assert written.body.ratio_threshold_percent == 12.5
    assert written.body.schedule_cron == "0 3 * * *"


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        (None, None),
        ("", None),
        # 半角・全角の空白・改行・タブだけなら説明なし。
        (" \u3000\n\t\r\n ", None),
        ("説明", "説明"),
        # 前後の空白(全角空白・改行を含む)だけを除き、中の空白・改行は保つ。
        ("\u3000\n 1 行目\n\n  3 行目\u3000 \n", "1 行目\n\n  3 行目"),
        # 中身は加工しない(HTML も、そのまま保存する。表示側でエスケープする)。
        ("<b>太字</b> & <script>", "<b>太字</b> & <script>"),
    ],
)
async def test_a_description_is_trimmed_and_a_blank_one_is_null_when_sent_to_the_crawler(
    service: SourceCommandService,
    crawler: FakeCrawlerClient,
    description: str | None,
    expected: str | None,
) -> None:
    await service.update(
        "docs", UpdateSourceBody.model_validate(update_body(description=description))
    )

    assert crawler.requests[0].arguments["settings"].description == expected


@pytest.mark.parametrize(
    "description",
    [
        "a" * 1000,
        "あ" * 1000,
        # サロゲートペア(UTF-16 では 2 単位、UTF-8 では 4 バイト)も 1 文字。
        "𠮷" * 1000,
        # 前後の空白は数えない。
        " \u3000\n" + "𠮷" * 1000 + "\n\u3000 ",
        # 中の改行は 1 文字として数える(末尾の改行は除かれる)。
        "a\n" * 499 + "ab",
    ],
)
async def test_a_description_of_exactly_1000_code_points_after_trimming_is_accepted(
    service: SourceCommandService, crawler: FakeCrawlerClient, description: str
) -> None:
    await service.update(
        "docs", UpdateSourceBody.model_validate(update_body(description=description))
    )

    assert len(crawler.requests) == 1
    sent = crawler.requests[0].arguments["settings"].description
    assert sent == description.strip()  # 前後の空白だけを除いた値が Crawler に渡る
    assert len(sent) == 1000


@pytest.mark.parametrize(
    "description",
    [
        "a" * 1001,
        "𠮷" * 1001,
        " \u3000\n" + "𠮷" * 1001 + "\n\u3000 ",
        "a\n" * 500 + "a",
        # 中の改行も数えるので、1,001 文字。
        "𠮷" * 500 + "\n" + "𠮷" * 500,
    ],
)
async def test_a_description_over_1000_code_points_after_trimming_is_a_range_violation_and_not_sent(
    service: SourceCommandService, crawler: FakeCrawlerClient, description: str
) -> None:
    body = UpdateSourceBody.model_validate(update_body(description=description))

    with pytest.raises(AdminApiError) as raised:
        await service.update("docs", body)

    assert raised.value.status_code == 400
    assert raised.value.details is not None
    assert [(e["field"], e["reason"]) for e in raised.value.details["errors"]] == [
        ("description", "range")
    ]
    assert crawler.requests == []


async def test_a_description_violation_is_returned_with_the_other_violations(
    service: SourceCommandService, crawler: FakeCrawlerClient
) -> None:
    body = UpdateSourceBody.model_validate(update_body(ttl_days=0, description="a" * 1001))

    with pytest.raises(AdminApiError) as raised:
        await service.update("docs", body)

    assert raised.value.details is not None
    assert [(e["field"], e["reason"]) for e in raised.value.details["errors"]] == [
        ("ttl_days", "range"),
        ("description", "range"),
    ]
    assert crawler.requests == []


async def test_the_description_in_the_response_is_the_one_the_crawler_saved(
    service: SourceCommandService, crawler: FakeCrawlerClient
) -> None:
    crawler.behavior.inject(
        "register_source", CrawlerSucceeded(201, crawler_source_body(description="保存された説明"))
    )

    written = await service.register(RegisterSourceBody.model_validate(register_body()))

    assert written.body.description == "保存された説明"


@pytest.mark.parametrize("description", [None, ...])
async def test_a_null_or_missing_description_in_the_crawler_response_is_null(
    service: SourceCommandService, crawler: FakeCrawlerClient, description: Any
) -> None:
    crawler.behavior.inject(
        "register_source", CrawlerSucceeded(201, crawler_source_body(description=description))
    )

    written = await service.register(RegisterSourceBody.model_validate(register_body()))

    assert written.body.description is None


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"ttl_days": ..., "ttl_seconds": ...}, [("ttl_days", "required")]),
        ({"ttl_seconds": 1}, [("ttl_days", "exclusive")]),
        ({"ttl_days": 0}, [("ttl_days", "range")]),
        ({"ratio_threshold_percent": 100.0}, [("ratio_threshold_percent", "range")]),
        ({"ratio_threshold_percent": 0.005}, [("ratio_threshold_percent", "format")]),
        ({"min_delete_count": -1}, [("min_delete_count", "range")]),
        (
            {"ttl_days": 0, "ratio_threshold_percent": -1, "min_delete_count": -1},
            [
                ("ttl_days", "range"),
                ("ratio_threshold_percent", "range"),
                ("min_delete_count", "range"),
            ],
        ),
    ],
)
async def test_an_invalid_value_is_a_400_with_every_violation_and_is_not_sent(
    service: SourceCommandService,
    crawler: FakeCrawlerClient,
    change: dict[str, Any],
    expected: list[tuple[str, str]],
) -> None:
    body = UpdateSourceBody.model_validate(update_body(**change))

    with pytest.raises(AdminApiError) as raised:
        await service.update("docs", body)

    assert raised.value.status_code == 400
    assert raised.value.details is not None
    assert [(e["field"], e["reason"]) for e in raised.value.details["errors"]] == expected
    assert crawler.requests == []


async def test_a_delete_job_has_no_options_and_the_lock_conflict_has_no_requested(
    service: SourceCommandService, crawler: FakeCrawlerClient
) -> None:
    accepted = await service.start_delete("docs")
    crawler.behavior.inject(
        "start_delete_job",
        CrawlerRejected(409, "lock_held", {"existing_job": {"job_id": "j"}}, None),
    )

    with pytest.raises(AdminApiError) as raised:
        await service.start_delete("docs")

    assert (accepted.job_type.value, accepted.force_delete, accepted.rewrite_mode) == (
        "source_delete",
        None,
        None,
    )
    assert raised.value.details is not None
    assert set(raised.value.details) == {"existing_job", "lock_state"}


# --- EP-05: `rerun_of`(削除の再実行の検証。B 3.5) ---

DELETE_JOB_ID = "delete-job-1"


def assert_rejected_without_relay(
    raised: pytest.ExceptionInfo[AdminApiError], crawler: Any
) -> None:
    """検証で止まった要求は、Crawler に送らない(誤削除を防ぐ本体)。"""
    assert crawler.requests == []
    assert raised.value.details is None


async def test_a_delete_without_rerun_of_is_relayed_without_reading_the_stores(
    service: SourceCommandService, crawler: FakeCrawlerClient, readers: InMemoryReaders
) -> None:
    # 設定もジョブもない(読んでいれば 404 になる)状態でも、従来どおり中継する。
    accepted = await service.start_delete("docs")

    assert accepted.job_type.value == "source_delete"
    assert [(r.operation, r.arguments) for r in crawler.requests] == [
        ("start_delete_job", {"source_id": "docs"})
    ]
    assert readers.behavior.calls_of("sources.get") == []
    assert readers.behavior.calls_of("jobs.latest_by_source") == []


async def test_a_rerun_of_the_failed_latest_delete_job_of_a_deleting_source_is_relayed_once(
    service: SourceCommandService, crawler: FakeCrawlerClient, readers: InMemoryReaders
) -> None:
    seed_delete_rerun_target(readers, delete_job_id=DELETE_JOB_ID)

    accepted = await service.start_delete("docs", DELETE_JOB_ID)

    assert accepted.job_type.value == "source_delete"
    # `rerun_of` は Crawler に渡さない(送る内容は `rerun_of` の有無で変わらない)。
    assert [(r.operation, r.arguments) for r in crawler.requests] == [
        ("start_delete_job", {"source_id": "docs"})
    ]


async def test_the_validation_reads_the_source_and_the_latest_job_of_the_path_source_only(
    service: SourceCommandService, readers: InMemoryReaders
) -> None:
    seed_delete_rerun_target(readers, "docs", delete_job_id=DELETE_JOB_ID)
    seed_delete_rerun_target(readers, "other", delete_job_id="other-delete-job")

    await service.start_delete("docs", DELETE_JOB_ID)

    assert [call.key for call in readers.behavior.calls_of("sources.get")] == ["docs"]
    assert [call.key for call in readers.behavior.calls_of("jobs.latest_by_source")] == ["docs"]


async def test_a_rerun_of_a_source_that_was_registered_again_is_rejected_and_not_relayed(
    service: SourceCommandService, crawler: FakeCrawlerClient, readers: InMemoryReaders
) -> None:
    """Issue #38: 古い削除ジョブ(`failed`)が残ったまま、同じ ID で `active` に再登録された。"""
    seed_delete_rerun_target(readers, source_status="active", delete_job_id=DELETE_JOB_ID)

    with pytest.raises(AdminApiError) as raised:
        await service.start_delete("docs", DELETE_JOB_ID)

    assert (raised.value.status_code, raised.value.code) == (409, "delete_rerun_not_allowed")
    assert_rejected_without_relay(raised, crawler)
    # 状態が `deleting` でなければ、削除ジョブは読まない。
    assert readers.behavior.calls_of("jobs.latest_by_source") == []


@pytest.mark.parametrize("source_status", ["paused", 1, None])
async def test_a_rerun_of_a_source_with_an_unreadable_status_is_rejected_and_not_relayed(
    service: SourceCommandService,
    crawler: FakeCrawlerClient,
    readers: InMemoryReaders,
    source_status: Any,
) -> None:
    seed_delete_rerun_target(readers, source_status=source_status, delete_job_id=DELETE_JOB_ID)

    with pytest.raises(AdminApiError) as raised:
        await service.start_delete("docs", DELETE_JOB_ID)

    assert raised.value.code == "delete_rerun_not_allowed"
    assert_rejected_without_relay(raised, crawler)


async def test_a_rerun_of_an_older_delete_job_is_rejected_and_not_relayed(
    service: SourceCommandService, crawler: FakeCrawlerClient, readers: InMemoryReaders
) -> None:
    """再登録 → 再削除で、最新の削除ジョブが別のものになった(古い ID を指定した)。"""
    seed_delete_rerun_target(readers, delete_job_id="delete-job-new", delete_job_status="failed")
    seed_job(
        readers, "delete-job-old", "docs", status="failed", job_type="source_delete", queued_at=-500
    )
    readers.refresh_search()

    with pytest.raises(AdminApiError) as raised:
        await service.start_delete("docs", "delete-job-old")

    assert raised.value.code == "delete_rerun_not_allowed"
    assert_rejected_without_relay(raised, crawler)


@pytest.mark.parametrize("status", ["queued", "running", "succeeded", "cancelled", "unknown", 7])
async def test_a_rerun_of_a_delete_job_that_is_not_failed_is_rejected_and_not_relayed(
    service: SourceCommandService, crawler: FakeCrawlerClient, readers: InMemoryReaders, status: Any
) -> None:
    seed_delete_rerun_target(readers, delete_job_id=DELETE_JOB_ID, delete_job_status=status)

    with pytest.raises(AdminApiError) as raised:
        await service.start_delete("docs", DELETE_JOB_ID)

    assert raised.value.code == "delete_rerun_not_allowed"
    assert_rejected_without_relay(raised, crawler)


async def test_a_rerun_without_any_delete_job_is_rejected_and_not_relayed(
    service: SourceCommandService, crawler: FakeCrawlerClient, readers: InMemoryReaders
) -> None:
    seed_delete_rerun_target(readers, delete_job_id=None)

    with pytest.raises(AdminApiError) as raised:
        await service.start_delete("docs", DELETE_JOB_ID)

    assert raised.value.code == "delete_rerun_not_allowed"
    assert_rejected_without_relay(raised, crawler)


async def test_a_crawl_job_of_the_same_id_is_not_a_delete_job_and_is_rejected(
    service: SourceCommandService, crawler: FakeCrawlerClient, readers: InMemoryReaders
) -> None:
    seed_delete_rerun_target(readers, delete_job_id=None)
    seed_job(readers, DELETE_JOB_ID, "docs", status="failed", job_type="crawl")
    readers.refresh_search()

    with pytest.raises(AdminApiError) as raised:
        await service.start_delete("docs", DELETE_JOB_ID)

    assert raised.value.code == "delete_rerun_not_allowed"
    assert_rejected_without_relay(raised, crawler)


async def test_a_rerun_of_a_missing_source_is_a_404_and_not_relayed(
    service: SourceCommandService, crawler: FakeCrawlerClient
) -> None:
    with pytest.raises(AdminApiError) as raised:
        await service.start_delete("docs", DELETE_JOB_ID)

    assert (raised.value.status_code, raised.value.code) == (404, "source_config_not_found")
    assert crawler.requests == []


async def test_a_failure_to_read_the_source_is_a_503_and_not_relayed(
    service: SourceCommandService, crawler: FakeCrawlerClient, readers: InMemoryReaders
) -> None:
    seed_delete_rerun_target(readers, delete_job_id=DELETE_JOB_ID)
    readers.behavior.inject("sources.get", STORE_UNAVAILABLE)

    with pytest.raises(AdminApiError) as raised:
        await service.start_delete("docs", DELETE_JOB_ID)

    assert (raised.value.status_code, raised.value.code) == (503, "unavailable")
    assert raised.value.retryable is True
    assert crawler.requests == []
    assert readers.behavior.calls_of("jobs.latest_by_source") == []


async def test_a_failure_to_read_the_latest_job_is_a_503_and_not_relayed(
    service: SourceCommandService, crawler: FakeCrawlerClient, readers: InMemoryReaders
) -> None:
    seed_delete_rerun_target(readers, delete_job_id=DELETE_JOB_ID)
    readers.behavior.inject("jobs.latest_by_source", STORE_UNAVAILABLE)

    with pytest.raises(AdminApiError) as raised:
        await service.start_delete("docs", DELETE_JOB_ID)

    assert (raised.value.status_code, raised.value.code) == (503, "unavailable")
    assert raised.value.retryable is True
    assert crawler.requests == []


@pytest.mark.parametrize(
    ("crawler_code", "crawler_status"), [("lock_held", 409), ("maintenance_enabled", 409)]
)
async def test_a_rejection_of_the_crawler_after_the_validation_is_mapped_as_before(
    service: SourceCommandService,
    crawler: FakeCrawlerClient,
    readers: InMemoryReaders,
    crawler_code: str,
    crawler_status: int,
) -> None:
    seed_delete_rerun_target(readers, delete_job_id=DELETE_JOB_ID)
    crawler.behavior.inject(
        "start_delete_job",
        CrawlerRejected(crawler_status, crawler_code, {"existing_job": {"job_id": "j"}}, None),
    )

    with pytest.raises(AdminApiError) as raised:
        await service.start_delete("docs", DELETE_JOB_ID)

    assert (raised.value.status_code, raised.value.code) == (crawler_status, crawler_code)
    # 検証は通ったので、Crawler には 1 回送っている。
    assert len(crawler.requests) == 1
