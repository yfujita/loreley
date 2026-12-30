"""admin のテストが使う、偽物での組み立て。"""

from collections.abc import Callable
from datetime import timedelta
from typing import Any

from loreley_api.admin import (
    AdminDependencies,
    AdminProbes,
    AdminReaders,
    AdminSettings,
    build_admin_dependencies,
)
from loreley_api.common.concurrency import BlockingRunner
from loreley_api.common.timestamps import format_instant
from loreley_api.identity import UserAdminService
from loreley_api.infrastructure.crawler_client import CrawlerClient
from loreley_api.infrastructure.opensearch import RequestRelay
from tests.api_config import make_admin_settings
from tests.fakes.clock import DEFAULT_NOW, FixedClock
from tests.fakes.fake_crawler_client import FakeCrawlerClient
from tests.fakes.fake_password_hasher import FakePasswordHasher
from tests.fakes.fake_probes import FakeProbes
from tests.fakes.fake_request_relay import FakeRequestRelay
from tests.fakes.in_memory_auth_store import InMemoryAuthStore
from tests.fakes.in_memory_readers import InMemoryReaders
from tests.fakes.inline_runner import InlineRunner

ADMIN_PREFIX = "/api/admin/v1"
# 入力の検証で、エラーの本文・ログに入力値が漏れないことの確認に使う値。
SENTINEL = "SENTINEL-INPUT-VALUE"


def at(seconds_from_now: float) -> str:
    """固定の現在時刻(`DEFAULT_NOW`)から `seconds_from_now` 秒後の、API の日時の書式。"""
    return format_instant(DEFAULT_NOW + timedelta(seconds=seconds_from_now))


def seed_job(
    readers: InMemoryReaders,
    job_id: str,
    source_id: str = "docs",
    *,
    status: str = "succeeded",
    queued_at: float = 0,
    **fields: Any,
) -> None:
    """`queued_at` は現在からの秒数(大きいほど新しい)。"""
    defaults = {"trigger": "manual", "force_delete": False, "rewrite_mode": False}
    readers.put_job(
        job_id,
        source_id=source_id,
        status=status,
        queued_at=at(queued_at),
        **{**defaults, **fields},
    )


def errors_of(response: Any) -> list[dict[str, str]]:
    """400 `invalid_request` の応答から、違反の一覧を取り出す。"""
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "invalid_request"
    return error["details"]["errors"]


def on_nth_call(
    readers: InMemoryReaders, operation: str, n: int, action: Callable[[], None]
) -> None:
    """`operation` の n 回目(1 起点)の呼び出しの直前に `action` を実行する。"""
    for _ in range(n - 1):
        readers.behavior.before(operation, lambda: None)
    readers.behavior.before(operation, action)


def make_admin_dependencies(
    readers: InMemoryReaders,
    clock: FixedClock,
    runner: InlineRunner | BlockingRunner,
    settings: AdminSettings | None = None,
    crawler: CrawlerClient | None = None,
    probes: AdminProbes | None = None,
    request_relay: RequestRelay | None = None,
    auth_store: InMemoryAuthStore | None = None,
) -> AdminDependencies:
    """`crawler`・`probes`・`request_relay` を渡さなければ、台本のない偽物(既定の成功)にする。

    利用者の保存先(`auth_store`)を渡さなければ、空の偽物にする。
    """
    return build_admin_dependencies(
        settings=settings if settings is not None else make_admin_settings(),
        clock=clock,
        # `BlockingRunner` の偽物(スレッドなし。実物は `tests/common/test_concurrency.py`)。
        runner=runner,  # type: ignore[arg-type]
        readers=AdminReaders(
            sources=readers.sources,
            jobs=readers.jobs,
            deletions=readers.deletions,
            search_index=readers.search_index,
            counts=readers.counts,
            cluster=readers.cluster,
        ),
        crawler=crawler if crawler is not None else FakeCrawlerClient(),
        probes=probes if probes is not None else FakeProbes().as_admin_probes(),
        request_relay=request_relay if request_relay is not None else FakeRequestRelay(),
        users=UserAdminService(
            store=auth_store if auth_store is not None else InMemoryAuthStore(),
            hasher=FakePasswordHasher(),
            clock=clock,
            is_public=False,
        ),
    )
