"""SEP-03 の元になる値(S 5.2。SC 8.1)。

`admin/derivation`(`source_summary.py`・`settings_view.py`・`job_view.py`)と同じ定義を、Search 内に
持つ(`admin` を import できないため。SC 8.2 (a))。Admin との違いは 2 つ。(a) `connector_type`・
`status` は契約で非 null なので、読めなければ行を除外する(Admin は `null`)。(b) 未知の `status` の
文字列は、Admin の `read_choice` は `null` だが、Search は S 2.6・SC 8.5 の案どおりそのまま返す。
`last_crawl.status` が保存値で、リース切れの導出(`stalled`)はしない。定義の本体(最新の `crawl`・
最大の `finished_at`・文書数)は Reader のクエリにあり、共有している。
"""

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta

from loreley_api.common.timestamps import format_instant
from loreley_api.search.base.models import LastCrawl, SourceSummary, UnreadableRecord
from loreley_api.search.derivation.values import (
    read_choice,
    read_instant_text,
    read_non_empty_str,
    read_str,
)

# `last_crawl.status` の保存値(B 2.11)。この中にない値は、読めない値として `null`。
CRAWL_JOB_STATUSES: frozenset[str] = frozenset(
    {"queued", "running", "succeeded", "partially_succeeded", "failed", "cancelled"}
)

_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def last_completed_at_of(epoch_millis: int | None) -> str | None:
    """成功・一部成功の `crawl` の `finished_at` の最大(エポックミリ秒)を、UTC ミリ秒の文字列に。

    なければ `None`。浮動小数の秒に直さない(ミリ秒の端数がずれるため)。
    """
    if epoch_millis is None:
        return None
    try:
        return format_instant(_EPOCH + timedelta(milliseconds=epoch_millis))
    except OverflowError:
        return None


def read_last_crawl(job: Mapping[str, object]) -> LastCrawl:
    """最新の `crawl` ジョブ記録の `_source` から。読めない項目は `None`。"""
    return LastCrawl(
        status=read_choice(job.get("status"), CRAWL_JOB_STATUSES),
        started_at=read_instant_text(job.get("started_at")),
        finished_at=read_instant_text(job.get("finished_at")),
    )


def read_source_summary(
    record_id: str,
    source: Mapping[str, object],
    *,
    latest_crawl: Mapping[str, object] | None,
    last_completed_epoch_millis: int | None,
    document_count: int,
) -> SourceSummary | UnreadableRecord:
    """`record_id` は `loreley-sources` の文書の `_id`(`source_id`)。

    `status` の未知の文字列と `connector_type` の任意の文字列は、除外せずそのまま返す(S 5.2)。
    `description` の空文字は「持たない」ものとして `None` にする(S 2.6)。
    `schedule_cron`・TTL などの項目は読まない(返さない。S 5.2)。
    """
    connector_type = read_str(source.get("connector_type"))
    status = read_str(source.get("status"))
    if connector_type is None or status is None:
        unreadable_names = tuple(
            name
            for name, value in (("connector_type", connector_type), ("status", status))
            if value is None
        )
        return UnreadableRecord(record_id, record_id, unreadable_names)
    return SourceSummary(
        source_id=record_id,
        connector_type=connector_type,
        description=read_non_empty_str(source.get("description")),
        status=status,
        document_count=document_count,
        last_crawl=read_last_crawl(latest_crawl) if latest_crawl is not None else None,
        last_completed_at=last_completed_at_of(last_completed_epoch_millis),
    )
