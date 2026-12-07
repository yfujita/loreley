"""SEP-03 の元になる値(S 5.2。SC 8.1)。"""

import pytest

from loreley_api.search.base.models import LastCrawl, SourceSummary, UnreadableRecord
from loreley_api.search.derivation.source_summary import (
    CRAWL_JOB_STATUSES,
    last_completed_at_of,
    read_last_crawl,
    read_source_summary,
)


def source_record(**overrides: object) -> dict[str, object]:
    record: dict[str, object] = {
        "connector_type": "wiki",
        "description": "社内 Wiki",
        "status": "active",
        # 返さない項目(設定の詳細・スケジュール)。
        "schedule_cron": "0 3 * * *",
        "config": {"base_url": "https://wiki.example.com"},
    }
    record.update(overrides)
    return record


@pytest.mark.parametrize(
    ("epoch_millis", "expected"),
    [
        (None, None),
        (0, "1970-01-01T00:00:00.000Z"),
        # ミリ秒の端数が落ちない(秒に丸めると `.000` になる値)。
        (1_700_000_000_123, "2023-11-14T22:13:20.123Z"),
        (1_700_000_000_999, "2023-11-14T22:13:20.999Z"),
        (1_795_478_400_000, "2026-11-24T00:00:00.000Z"),
        # 範囲を超える値は読めない(`null`)。
        (10**18, None),
        (-(10**18), None),
    ],
)
def test_the_epoch_milliseconds_become_a_utc_millisecond_string(
    epoch_millis: int | None, expected: str | None
) -> None:
    assert last_completed_at_of(epoch_millis) == expected


def test_the_stored_job_statuses_are_the_six_values_of_the_design() -> None:
    assert sorted(CRAWL_JOB_STATUSES) == sorted(
        ["queued", "running", "succeeded", "partially_succeeded", "failed", "cancelled"]
    )


def test_the_last_crawl_keeps_the_stored_status_and_the_instants() -> None:
    job = {
        "status": "running",
        "started_at": "2026-11-20T10:00:00+09:00",
        "finished_at": None,
        "lease_expires_at": "2026-11-20T01:05:00Z",
    }

    assert read_last_crawl(job) == LastCrawl(
        status="running", started_at="2026-11-20T01:00:00.000Z", finished_at=None
    )


@pytest.mark.parametrize("status", sorted(CRAWL_JOB_STATUSES))
def test_the_lease_is_not_derived_so_the_stored_status_is_returned(status: str) -> None:
    """リース切れの導出(`stalled`)はしない(S 5.2)。保存値をそのまま返す。"""
    job = {"status": status, "lease_expires_at": "2000-01-01T00:00:00Z"}

    assert read_last_crawl(job).status == status


@pytest.mark.parametrize("status", ["stalled", "unknown", "", None, 3, ["running"]])
def test_an_unreadable_crawl_status_is_none(status: object) -> None:
    assert read_last_crawl({"status": status}).status is None


def test_a_job_without_any_field_is_all_none() -> None:
    assert read_last_crawl({}) == LastCrawl(status=None, started_at=None, finished_at=None)


@pytest.mark.parametrize("value", ["not a date", "2026-11-20T01:00:00", 12345, True])
def test_an_unreadable_instant_of_the_crawl_is_none(value: object) -> None:
    assert read_last_crawl({"started_at": value, "finished_at": value}) == LastCrawl(
        status=None, started_at=None, finished_at=None
    )


def test_a_source_with_a_crawl_and_a_completion_time() -> None:
    summary = read_source_summary(
        "docs-share",
        source_record(),
        latest_crawl={
            "status": "succeeded",
            "started_at": "2026-11-20T01:00:00Z",
            "finished_at": "2026-11-20T01:10:00Z",
        },
        last_completed_epoch_millis=1_700_000_000_123,
        document_count=42,
    )

    assert summary == SourceSummary(
        source_id="docs-share",
        connector_type="wiki",
        description="社内 Wiki",
        status="active",
        document_count=42,
        last_crawl=LastCrawl(
            status="succeeded",
            started_at="2026-11-20T01:00:00.000Z",
            finished_at="2026-11-20T01:10:00.000Z",
        ),
        last_completed_at="2023-11-14T22:13:20.123Z",
    )


def test_a_source_that_has_never_been_crawled_has_no_last_crawl() -> None:
    summary = read_source_summary(
        "new-source",
        source_record(),
        latest_crawl=None,
        last_completed_epoch_millis=None,
        document_count=0,
    )

    assert isinstance(summary, SourceSummary)
    assert summary.last_crawl is None
    assert summary.last_completed_at is None
    assert summary.document_count == 0


def test_the_last_crawl_and_the_last_completion_are_independent() -> None:
    """最新の `crawl` が失敗でも、過去に成功した時刻は残る(別の定義。S 5.2)。"""
    summary = read_source_summary(
        "docs-share",
        source_record(),
        latest_crawl={"status": "failed"},
        last_completed_epoch_millis=0,
        document_count=3,
    )

    assert isinstance(summary, SourceSummary)
    assert summary.last_crawl is not None
    assert summary.last_crawl.status == "failed"
    assert summary.last_completed_at == "1970-01-01T00:00:00.000Z"


@pytest.mark.parametrize("status", ["active", "deleting", "paused", "something-new"])
def test_an_unknown_source_status_is_returned_as_it_is(status: str) -> None:
    summary = read_source_summary(
        "s",
        source_record(status=status),
        latest_crawl=None,
        last_completed_epoch_millis=None,
        document_count=1,
    )

    assert isinstance(summary, SourceSummary)
    assert summary.status == status


def test_any_connector_type_string_is_returned_as_it_is() -> None:
    summary = read_source_summary(
        "s",
        source_record(connector_type="custom-x"),
        latest_crawl=None,
        last_completed_epoch_millis=None,
        document_count=1,
    )

    assert isinstance(summary, SourceSummary)
    assert summary.connector_type == "custom-x"


@pytest.mark.parametrize("value", [None, 5, ["a"], ""])
def test_a_description_that_is_not_a_string_or_is_empty_is_none(value: object) -> None:
    summary = read_source_summary(
        "s",
        source_record(description=value),
        latest_crawl=None,
        last_completed_epoch_millis=None,
        document_count=1,
    )

    assert isinstance(summary, SourceSummary)
    assert summary.description is None


@pytest.mark.parametrize("value", [" ", "社内 Wiki"])
def test_a_non_empty_description_is_returned_as_it_is(value: str) -> None:
    summary = read_source_summary(
        "s",
        source_record(description=value),
        latest_crawl=None,
        last_completed_epoch_millis=None,
        document_count=1,
    )

    assert isinstance(summary, SourceSummary)
    assert summary.description == value


@pytest.mark.parametrize(
    ("overrides", "expected_names"),
    [
        ({"connector_type": None}, ("connector_type",)),
        ({"connector_type": 5}, ("connector_type",)),
        ({"status": None}, ("status",)),
        ({"status": ["active"]}, ("status",)),
        ({"connector_type": None, "status": None}, ("connector_type", "status")),
    ],
)
def test_a_source_without_a_readable_connector_type_or_status_is_unreadable(
    overrides: dict[str, object], expected_names: tuple[str, ...]
) -> None:
    result = read_source_summary(
        "docs-share",
        source_record(**overrides),
        latest_crawl=None,
        last_completed_epoch_millis=None,
        document_count=1,
    )

    assert result == UnreadableRecord("docs-share", "docs-share", expected_names)


def test_a_source_with_missing_keys_is_unreadable() -> None:
    result = read_source_summary(
        "docs-share", {}, latest_crawl=None, last_completed_epoch_millis=None, document_count=0
    )

    assert result == UnreadableRecord("docs-share", "docs-share", ("connector_type", "status"))


def test_an_unreadable_source_carries_no_value() -> None:
    result = read_source_summary(
        "docs-share",
        source_record(connector_type={"x": "SENTINEL-VALUE"}, description="SENTINEL"),
        latest_crawl=None,
        last_completed_epoch_millis=None,
        document_count=0,
    )

    assert isinstance(result, UnreadableRecord)
    assert "SENTINEL" not in repr(result)


def test_the_settings_of_the_source_are_not_part_of_the_summary() -> None:
    summary = read_source_summary(
        "s", source_record(), latest_crawl=None, last_completed_epoch_millis=None, document_count=1
    )

    assert isinstance(summary, SourceSummary)
    assert not {"schedule_cron", "config"} & set(vars(summary))
