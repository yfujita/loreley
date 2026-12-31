"""文書ごとの結果(登録・スキップ・原本サイズ超過)の記録と計数(architecture 6.2〜6.5)。

スキップ記録・原本サイズ超過記録の書き込み(`jobs` のファサード経由)、件数の集計、連続スキップの
計数、クロール状態の文書の結果の書き出し(crawl-state の 4.4)を、1 か所で行う。取得段階と登録段階が
同じ規則を使う。

状態の結果は、件数と時間のどちらかでまとめて書き、チャンクの終わりに `flush` する。失敗で終える
ときは書かない(未処理のまま残り、再開時に処理し直す)。ただし、連続スキップの上限で失敗する
ときは、書いてから失敗する(crawl-state の 6.3)。スキップ記録・原本サイズ超過記録は、状態より先に
書く。
"""

import logging
from datetime import datetime, timedelta

from loreley_crawler.common.clock import Clock
from loreley_crawler.common.log_context import ContextLogger
from loreley_crawler.crawl.constants import LOCAL_CHECKS
from loreley_crawler.crawl.failure import CrawlFailure
from loreley_crawler.crawl.run_record import RunRecord, call_store
from loreley_crawler.crawl.skip_counter import ConsecutiveSkipCounter
from loreley_crawler.crawl.tally import RegistrationTally
from loreley_crawler.crawl_state import (
    CrawlStateStore,
    DocumentOutcome,
    DocumentStatus,
    RegisteredChange,
)
from loreley_crawler.documents import EnumeratedDocument
from loreley_crawler.infrastructure.indexer_client import DocumentRegistered
from loreley_crawler.jobs import (
    DocumentRecords,
    FailureReason,
    JobContext,
    OversizeDetector,
    SkipStage,
)

logger = ContextLogger(logging.getLogger(__name__))

# 最初の結果待ちから、この時間がたったら書き出す。
_MAX_SETTLE_DELAY = timedelta(seconds=5)

# スキップ記録の `reason`: 失敗の分類名と短い固定文(architecture 3.3.3)。Connector・Indexer の
# 説明文(`message`)は載せない。
_SKIP_REASON_TEXTS = {
    "fetch_not_found": "取得時に文書が見つからなかった",
    "fetch_permission_denied": "取得の権限がなかった",
    "fetch_transient": "取得の一時的な失敗が続いた",
    "connector_internal_error": "Connector の想定外の例外",
    "document_rejected": "Indexer が文書を拒否した",
}


class DocumentOutcomeRecorder:
    def __init__(
        self,
        *,
        context: JobContext,
        source_id: str,
        document_records: DocumentRecords,
        tally: RegistrationTally,
        skip_counter: ConsecutiveSkipCounter,
        store: CrawlStateStore,
        run_record: RunRecord,
        clock: Clock,
        settle_documents_limit: int,
    ) -> None:
        self._context = context
        self._source_id = source_id
        self._document_records = document_records
        self._tally = tally
        self._skip_counter = skip_counter
        self._store = store
        self._run_record = run_record
        self._clock = clock
        self._settle_documents_limit = settle_documents_limit
        self._pending: list[DocumentOutcome] = []
        self._first_pending_at: datetime | None = None

    def record_registered(self, result: DocumentRegistered) -> None:
        """Indexer が `status: ok` を返した。"""
        self._tally.record_registered(result)
        self._settle(
            DocumentOutcome(
                result.document_id,
                DocumentStatus.REGISTERED,
                RegisteredChange(result.change.value),
                result.extract_failed,
            )
        )

    def record_skip(
        self, document: EnumeratedDocument, *, stage: SkipStage, failure_name: str, attempts: int
    ) -> None:
        """文書をスキップする。連続が規定の件数に達したら `CrawlFailure`(`skip_limit_exceeded`)。
        再試行の文書は、連続に数えない。

        `failure_name` は失敗の分類名(interface 6.2)か Indexer の失敗種別名。
        """
        self._document_records.record_skip(
            job_id=self._context.job_id,
            source_id=self._source_id,
            document_id=document.document_id,
            external_id=document.external_id,
            stage=stage,
            reason=_skip_reason(failure_name),
            attempts=attempts,
            retrier=self._context.retrier(LOCAL_CHECKS),
        )
        self._tally.record_skipped()
        outcome = DocumentOutcome(document.document_id, DocumentStatus.SKIPPED)
        if document.is_retry:
            self._settle(outcome)
            self._skip_counter.record_retry_skip()
            return
        if not self._skip_counter.record_skip(stage):
            self._settle(outcome)
            return
        self._save_before_failing(outcome)
        raise CrawlFailure(
            FailureReason.SKIP_LIMIT_EXCEEDED,
            f"{stage.value} 段階で連続 {self._skip_counter.limit} 件スキップした"
            f"(直近の失敗: {failure_name})",
        )

    def record_oversize(
        self, document: EnumeratedDocument, *, detected_by: OversizeDetector, size: int | None
    ) -> None:
        """原本サイズ超過を記録する。スキップではなく、計数もリセットもしない(6.3・6.5)。"""
        self._document_records.record_oversize(
            job_id=self._context.job_id,
            source_id=self._source_id,
            document_id=document.document_id,
            external_id=document.external_id,
            detected_by=detected_by,
            size=size,
            retrier=self._context.retrier(LOCAL_CHECKS),
        )
        self._tally.record_oversize()
        self._settle(DocumentOutcome(document.document_id, DocumentStatus.OVERSIZE))

    def flush(self) -> None:
        """結果待ちを状態に書き出す。"""
        if not self._pending:
            return
        outcomes = list(self._pending)
        call_store(
            self._context,
            lambda: self._store.settle_documents(self._run_record.ref, outcomes),
        )
        self._pending.clear()
        self._first_pending_at = None
        self._run_record.update_if_stale()

    def _save_before_failing(self, outcome: DocumentOutcome) -> None:
        """連続スキップの上限で失敗する前に、結果待ちを書く。失敗しても、元の失敗を上書きしない。

        書かないと、スキップした文書が再試行の印のない未処理のまま残り、再開が同じ件数を数え直して、
        同じ場所で失敗し続ける。
        """
        self._pending.append(outcome)
        try:
            self.flush()
        except Exception as error:
            logger.warning(
                "could not save the outcomes before failing: error=%s", type(error).__name__
            )

    def _settle(self, outcome: DocumentOutcome) -> None:
        if self._first_pending_at is None:
            self._first_pending_at = self._clock.now()
        self._pending.append(outcome)
        is_full = len(self._pending) >= self._settle_documents_limit
        if is_full or self._clock.now() - self._first_pending_at >= _MAX_SETTLE_DELAY:
            self.flush()


def _skip_reason(failure_name: str) -> str:
    text = _SKIP_REASON_TEXTS.get(failure_name)
    return failure_name if text is None else f"{failure_name}: {text}"
