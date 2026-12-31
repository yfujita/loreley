"""クロール状態の掃除(crawl-state の 8章)。

Job Runner のスレッドが、ジョブを実行していない合間に呼ぶ。消すのは `active` でない実行の対象・
文書だけで、どのジョブも使わない。実行の記録を書くのも掃除をするのも同じスレッドだけなので、
所有権の確認は要らない。
"""

import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta

from loreley_crawler.common.clock import Clock
from loreley_crawler.common.log_context import ContextLogger
from loreley_crawler.crawl.resume import EXPIRED_REASON, is_expired
from loreley_crawler.crawl_state import CrawlStateStore, RunStatus

logger = ContextLogger(logging.getLogger(__name__))

# 1 回の掃除の長さの上限。待っているジョブを長く待たせないため。
_MAX_DURATION = timedelta(seconds=10)


class CrawlStateCleaner:
    def __init__(
        self,
        *,
        store: CrawlStateStore,
        clock: Clock,
        resume_max_age_seconds: int,
        delete_batch_size: int,
    ) -> None:
        self._store = store
        self._clock = clock
        self._max_age = timedelta(seconds=resume_max_age_seconds)
        self._delete_batch_size = delete_batch_size

    def __call__(self, is_stop_requested: Callable[[], bool]) -> bool:
        """期限切れの実行を再開できないものにし、参照されない対象・文書を消す。

        時間切れか停止の要求でやり残したら真。失敗は WARN にして、次の機会に回す(偽)。
        """
        deadline = self._clock.now() + _MAX_DURATION
        try:
            self._expire_old_runs()
            return self._delete_unreferenced_items(deadline, is_stop_requested)
        except Exception as error:
            logger.warning("could not clean up the crawl state: error=%s", type(error).__name__)
            return False

    def _expire_old_runs(self) -> None:
        now = self._clock.now()
        for run in self._store.list_runs():
            state = run.state
            if state.status is RunStatus.ACTIVE and is_expired(
                state, now=now, max_age=self._max_age
            ):
                expired = replace(
                    state, status=RunStatus.UNRESUMABLE, unresumable_reason=EXPIRED_REASON
                )
                self._store.save_run(expired, expected=run)

    def _delete_unreferenced_items(
        self, deadline: datetime, is_stop_requested: Callable[[], bool]
    ) -> bool:
        num_deleted = 0
        has_leftover = True
        while has_leftover and not is_stop_requested() and self._clock.now() < deadline:
            num_in_page = self._store.delete_unreferenced_items(limit=self._delete_batch_size)
            num_deleted += num_in_page
            has_leftover = num_in_page > 0
        if num_deleted > 0:
            logger.info("deleted crawl state: items=%d has_leftover=%s", num_deleted, has_leftover)
        return has_leftover
