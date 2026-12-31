"""再開の判定と、再開の開始の手順(crawl-state の 5章)。

判定(`decide_resume`)は、読み取りを引数の関数で受け取る純粋な関数。再開の開始は、次の順に行う
(呼ぶのは `CrawlRun`)。R0 列挙を開く → R1 実行の記録を今のジョブのものにする(`RunRecord.resume`)
→ R2 `return_skipped` → R3 `resend_last_seen` → R4 起点の登録と件数の確認。どこで落ちても、次の
再開が R0 からやり直せる(各手順は冪等)。
"""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from loreley_crawler.common.log_context import ContextLogger
from loreley_crawler.crawl.run_record import call_store
from loreley_crawler.crawl_state import (
    Compatibility,
    CrawlStateStore,
    DocumentOutcome,
    DocumentStatus,
    MalformedRun,
    RunRef,
    RunState,
    RunStatus,
    StoredRun,
)
from loreley_crawler.jobs import JobContext

logger = ContextLogger(logging.getLogger(__name__))

EXPIRED_REASON = "expired"

# `return_skipped_to_pending` を 1 回に呼ぶ件数。
_RETURN_BATCH_SIZE = 1_000
# `last-seen` の送り直しで、何件ごとに経過をログに出すか。
_PROGRESS_LOG_INTERVAL = 10_000


class NewRunReason(StrEnum):
    """再開を指定したのに、新規にした理由(crawl-state の 5.2)。"""

    NO_SAVED_STATE = "no_saved_state"
    CRAWLER_CHANGED = "crawler_changed"
    EXPIRED = "expired"
    PREVIOUS_RUN_NOT_RESUMABLE = "previous_run_not_resumable"
    SOURCE_CONFIG_CHANGED = "source_config_changed"
    OPTIONS_CHANGED = "options_changed"


@dataclass(frozen=True)
class NewRun:
    reason: NewRunReason | None  # 再開の指定がなければ None


@dataclass(frozen=True)
class ResumableRun:
    stored: StoredRun
    enumerated_count: int  # 保存されている状態から数えた列挙数


def decide_resume(
    *,
    requested: bool,
    load_run: Callable[[], StoredRun | MalformedRun | None],
    compatibility: Compatibility,
    now: datetime,
    max_age: timedelta,
    has_job_succeeded: Callable[[str], bool],
    count_enumerated: Callable[[RunRef], int],
) -> NewRun | ResumableRun:
    """crawl-state の 5.2 の表を上から順に見る。再開できないときも拒否せず、新規にする。"""
    if not requested:
        return NewRun(None)
    stored = load_run()
    if stored is None:
        return NewRun(NewRunReason.NO_SAVED_STATE)
    if isinstance(stored, MalformedRun):
        return NewRun(NewRunReason.CRAWLER_CHANGED)
    state = stored.state
    # 完了したのに、記録を消せなかった実行。
    if has_job_succeeded(state.job_id):
        return NewRun(NewRunReason.NO_SAVED_STATE)
    reason = _find_reason_not_to_resume(state, compatibility, now=now, max_age=max_age)
    if reason is not None:
        return NewRun(reason)
    # 文書の記録が欠けた状態を使うと、欠けた文書に `last-seen` が送られず、件数の照合も合って
    # しまうので、期限の後に誤って削除される。多いのは正常(最後の記録の更新の後に足した分)。
    enumerated_count = count_enumerated(state.ref)
    if enumerated_count < state.expected_enumerated_count:
        return NewRun(NewRunReason.PREVIOUS_RUN_NOT_RESUMABLE)
    return ResumableRun(stored, enumerated_count)


def is_expired(state: RunState, *, now: datetime, max_age: timedelta) -> bool:
    """最終更新から、再開できる期間を過ぎた。"""
    return now - state.updated_at > max_age


def _find_reason_not_to_resume(
    state: RunState, current: Compatibility, *, now: datetime, max_age: timedelta
) -> NewRunReason | None:
    saved = state.compatibility
    if (saved.format_version, saved.max_raw_bytes) != (
        current.format_version,
        current.max_raw_bytes,
    ):
        return NewRunReason.CRAWLER_CHANGED
    if state.unresumable_reason == EXPIRED_REASON or is_expired(state, now=now, max_age=max_age):
        return NewRunReason.EXPIRED
    if state.status is RunStatus.UNRESUMABLE:
        return NewRunReason.PREVIOUS_RUN_NOT_RESUMABLE
    if (saved.connector_type, saved.connector_config_digest) != (
        current.connector_type,
        current.connector_config_digest,
    ):
        return NewRunReason.SOURCE_CONFIG_CHANGED
    if (saved.force_delete, saved.rewrite_mode) != (current.force_delete, current.rewrite_mode):
        return NewRunReason.OPTIONS_CHANGED
    return None


def return_skipped(context: JobContext, store: CrawlStateStore, ref: RunRef) -> None:
    """R2: スキップした対象と文書を、未処理に戻す。中断の原因で飛ばした分を取りこぼさないため。"""
    while call_store(
        context, lambda: store.return_skipped_to_pending(ref, limit=_RETURN_BATCH_SIZE)
    ):
        pass


def resend_last_seen(
    *,
    context: JobContext,
    store: CrawlStateStore,
    ref: RunRef,
    report_last_seen: Callable[[Sequence[str]], list[str]],
) -> None:
    """R3: 処理済みの文書すべてに `last-seen` を送り直す。

    索引にない登録済みの文書は、未処理に戻す。原本サイズ超過の文書は、索引にないのが正常なので
    戻さない。`report_last_seen` は、索引にない `document_id` を返し、要請の前に取り消し・所有権を
    確認する。
    """
    # 走査の途中の Store 層の異常は、走査ごとやり直す(送り直しは冪等)。
    call_store(context, lambda: _resend_once(store, ref, report_last_seen))


def _resend_once(
    store: CrawlStateStore, ref: RunRef, report_last_seen: Callable[[Sequence[str]], list[str]]
) -> None:
    num_sent = 0
    for status in (DocumentStatus.REGISTERED, DocumentStatus.OVERSIZE):
        for document_ids in store.iterate_document_ids(ref, status):
            missing_ids = report_last_seen(document_ids)
            if status is DocumentStatus.REGISTERED and missing_ids:
                outcomes = [DocumentOutcome(i, DocumentStatus.PENDING) for i in missing_ids]
                store.settle_documents(ref, outcomes)
            num_logged = num_sent // _PROGRESS_LOG_INTERVAL
            num_sent += len(document_ids)
            if num_sent // _PROGRESS_LOG_INTERVAL > num_logged:
                logger.info("resending last-seen: sent=%d", num_sent)
