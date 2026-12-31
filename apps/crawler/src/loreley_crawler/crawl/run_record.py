"""クロール状態の実行の記録と、状態ストアの呼び出し(crawl-state の 4.3・5.4・5.5・6章)。"""

import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta

from loreley_crawler.common.clock import Clock
from loreley_crawler.common.errors import is_store_unavailable
from loreley_crawler.common.log_context import ContextLogger
from loreley_crawler.crawl.constants import LOCAL_CHECKS, NO_CHECKS
from loreley_crawler.crawl_state import (
    Compatibility,
    CrawlStateStore,
    MalformedRun,
    RunRef,
    RunState,
    RunStatus,
    StoredRun,
)
from loreley_crawler.jobs import Check, JobContext

logger = ContextLogger(logging.getLogger(__name__))

# 書き出しのたびに実行の記録(最終更新と列挙数)を書き直さないための間隔。
_COUNT_UPDATE_INTERVAL = timedelta(seconds=60)


def call_store[T](
    context: JobContext, operation: Callable[[], T], *, checks: Check = LOCAL_CHECKS
) -> T:
    """状態ストアの操作を、まるごと再試行する(ストアは内部で再試行しない)。"""
    return context.retrier(checks).run(operation, is_retryable_error=is_store_unavailable)


class RunRecord:
    """1 つのジョブが進める実行の記録。`enumerated_count` はジョブが数えた列挙数を返す。

    `ref` は、新規の実行のもの。再開(`resume`)した後は、引き継いだ実行のものになる。
    """

    def __init__(
        self,
        *,
        context: JobContext,
        store: CrawlStateStore,
        clock: Clock,
        ref: RunRef,
        enumerated_count: Callable[[], int],
    ) -> None:
        self._context = context
        self._store = store
        self._clock = clock
        self._ref = ref
        self._enumerated_count = enumerated_count
        self._stored: StoredRun | None = None

    @property
    def ref(self) -> RunRef:
        return self._ref

    def start_new(self, *, compatibility: Compatibility, started_at: datetime) -> None:
        """新しい実行の記録を書く。そのソースに前の実行の記録があれば置き換える。"""
        existing = call_store(self._context, lambda: self._store.load_run(self._ref.source_id))
        state = RunState(
            ref=self._ref,
            job_id=self._context.job_id,
            attempt=1,
            status=RunStatus.ACTIVE,
            unresumable_reason=None,
            compatibility=compatibility,
            started_at=started_at,
            updated_at=self._clock.now(),
            expected_enumerated_count=0,
        )
        self._save(state, expected=existing, checks=LOCAL_CHECKS)

    def resume(self, stored: StoredRun, *, enumerated_count: int) -> None:
        """保存された実行を、今のジョブのものにする(crawl-state の 5.5 の R1)。"""
        self._ref = stored.state.ref
        state = replace(
            stored.state,
            job_id=self._context.job_id,
            attempt=stored.state.attempt + 1,
            updated_at=self._clock.now(),
            expected_enumerated_count=enumerated_count,
        )
        self._save(state, expected=stored, checks=LOCAL_CHECKS)

    def save_expected_count(self) -> None:
        """列挙数と最終更新を書く(crawl-state の 6.2 の E3)。失敗は呼び出し側に伝える。"""
        if self._stored is None:
            raise RuntimeError("the run has not started")
        self._update(self._stored, checks=LOCAL_CHECKS)

    def update_if_stale(self) -> None:
        """前回の更新から間隔がたっていれば、列挙数と最終更新を書く。"""
        stored = self._stored
        if stored is None:
            return
        if self._clock.now() - stored.state.updated_at >= _COUNT_UPDATE_INTERVAL:
            self._update(stored, checks=LOCAL_CHECKS)

    def record_abnormal_end(self, unresumable_reason: str | None) -> None:
        """失敗・取り消しで終えるときの記録(crawl-state の 6.3)。失敗しても結果は変えない。

        `unresumable_reason` があれば、再開できない実行にする。
        """
        if self._stored is None:
            return
        try:
            # 取り消しや所有権の喪失の後にも書くので、確認点を通さない。
            self._update(self._stored, checks=NO_CHECKS, unresumable_reason=unresumable_reason)
        except Exception as error:
            logger.warning("could not record the end of the run: error=%s", type(error).__name__)

    def remove(self) -> None:
        """終了通知が受理された実行の記録を消す。失敗しても結果は変えない(掃除で片づく)。"""
        stored = self._stored
        if stored is None:
            return
        try:
            call_store(self._context, lambda: self._store.remove_run(stored), checks=NO_CHECKS)
        except Exception as error:
            logger.warning("could not remove the finished run: error=%s", type(error).__name__)
            return
        self._stored = None

    def _update(
        self, stored: StoredRun, *, checks: Check, unresumable_reason: str | None = None
    ) -> None:
        state = replace(
            stored.state,
            updated_at=self._clock.now(),
            # 実行の中で文書は増えるだけなので、減らして書かない。再開の準備の途中で終えるジョブは
            # まだ数えていないため、そのまま書くと、記録の欠落を見つける手がかりが消える。
            expected_enumerated_count=max(
                stored.state.expected_enumerated_count, self._enumerated_count()
            ),
        )
        if unresumable_reason is not None:
            state = replace(
                state, status=RunStatus.UNRESUMABLE, unresumable_reason=unresumable_reason
            )
        self._save(state, expected=stored, checks=checks)

    def _save(
        self, state: RunState, *, expected: StoredRun | MalformedRun | None, checks: Check
    ) -> None:
        self._stored = call_store(
            self._context,
            lambda: self._store.save_run(state, expected=expected),
            checks=checks,
        )
