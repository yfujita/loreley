"""中断と再開のテストの共通部品。

`World` は、プロセスをまたいで残るもの(`loreley-jobs`・`loreley-sources`・クロール状態・Indexer の
検索インデックス)を持つ。`run_attempt` は、そのたびに作り直すもの(ストアのインスタンス・Connector・
`CrawlExecutor`・`JobContext`・ハートビート)を組み立てて、1 つのジョブを実行する。

`Fuse` は、ストア・Indexer・ジョブ記録の操作を数え、指定した回で `ProcessKilled` を送出する
(プロセスが落ちたのと同じく、後始末の処理を通らないように `BaseException`)。

`IndexModel` は、実 Indexer の検索インデックスと削除の判定(件数照合と期限削除)を模す。
"""

from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from loreley_crawler.connectors.interface import ConnectorType
from loreley_crawler.connectors.registry import FILE_SYSTEM, ConnectorRegistry
from loreley_crawler.crawl import (
    CrawlDependencies,
    CrawlExecutor,
    CrawlSettings,
    CrawlStateCleaner,
)
from loreley_crawler.crawl_state import PendingTarget
from loreley_crawler.documents import DocumentsSettings
from loreley_crawler.infrastructure.indexer_client import (
    BatchReply,
    BatchResults,
    Change,
    DocumentRegistered,
    DocumentToRegister,
    FinishOutcome,
    FinishReply,
    LastSeenEntry,
    LastSeenReply,
    LastSeenResult,
    LastSeenResults,
    StartReply,
    Succeeded,
)
from loreley_crawler.jobs import DocumentRecords, JobContext, JobHistory
from loreley_crawler.jobs.locks import Heartbeat, LeaseSet
from loreley_crawler.sources import SourceSettingsInput, SourceStatus
from loreley_crawler.sources.records import build_body
from tests.crawl.support import RecordingIndexerClient, make_retrier
from tests.fakes.behavior import FakeBehavior, Intercepted
from tests.fakes.crawl_state_store import MemoryCrawlStateData, MemoryCrawlStateStore
from tests.jobs.locks.support import SETTINGS as HEARTBEAT_SETTINGS
from tests.jobs.locks.support import ManualWaiter
from tests.jobs.support import SOURCE_ID, JobsEnv, make_env

TTL_SECONDS = 3_600
# TTL より長く、再開できる期間より短い中断。前の試行で見た文書は、送り直さなければ期限切れになる。
INTERRUPTION_SECONDS = 24 * 60 * 60

# 書き出しと取り出しの単位を小さくして、止める位置を増やす。
SMALL_SETTINGS = CrawlSettings(
    chunk_size=2,
    last_seen_max_ids=2,
    batch_max_documents=2,
    crawl_state_target_page_size=2,
    crawl_state_settle_targets=2,
    crawl_state_settle_documents=2,
    crawl_state_write_batch_size=2,
)


class ProcessKilled(BaseException):
    pass


class Fuse:
    """`arm(n)` の後の n 回目の操作で `ProcessKilled`。`partial` なら、まとめ書きは半分反映する。"""

    def __init__(self) -> None:
        self.num_operations = 0
        self.operations: list[str] = []  # `arm` の後に数えた操作名(順)
        self._blow_at: int | None = None
        self.partial = False
        self._is_suspended = False

    def arm(self, blow_at: int | None, *, partial: bool = False) -> None:
        self.num_operations = 0
        if blow_at is not None:
            self.operations = []
        self._blow_at = blow_at
        self.partial = partial

    def is_next(self) -> bool:
        return self.num_operations + 1 == self._blow_at

    def tick(self, operation: str | None = None) -> None:
        if self._is_suspended:
            return
        if operation is not None:
            self.operations.append(operation)
        self.num_operations += 1
        if self.num_operations == self._blow_at:
            raise ProcessKilled

    def apply_part(self, apply: Callable[[], object]) -> None:
        """数えずに `apply` して、今の操作の位置で止める。"""
        self._is_suspended = True
        try:
            apply()
        finally:
            self._is_suspended = False
        self.tick()


class FusedBehavior(FakeBehavior):
    def __init__(self, fuse: Fuse) -> None:
        super().__init__()
        self._fuse = fuse

    def enter(self, operation: str, key: str | None = None) -> Intercepted | None:
        self._fuse.tick(operation)
        return super().enter(operation, key)


class FusedStore(MemoryCrawlStateStore):
    def __init__(self, data: MemoryCrawlStateData, fuse: Fuse) -> None:
        super().__init__(data, page_size=2)
        self.behavior = FusedBehavior(fuse)
        self._fuse = fuse

    def add_targets(self, ref: Any, targets: Sequence[Any]) -> dict[str, PendingTarget]:
        self._stop_midway(super().add_targets, ref, targets)
        return super().add_targets(ref, targets)

    def add_documents(self, ref: Any, documents: Sequence[Any]) -> Any:
        self._stop_midway(super().add_documents, ref, documents)
        return super().add_documents(ref, documents)

    def settle_targets(self, ref: Any, settlements: Sequence[Any]) -> None:
        self._stop_midway(super().settle_targets, ref, settlements)
        super().settle_targets(ref, settlements)

    def settle_documents(self, ref: Any, outcomes: Sequence[Any]) -> None:
        self._stop_midway(super().settle_documents, ref, outcomes)
        super().settle_documents(ref, outcomes)

    def _stop_midway(
        self, write: Callable[[Any, Sequence[Any]], object], ref: Any, items: Sequence[Any]
    ) -> None:
        if self._fuse.partial and self._fuse.is_next() and len(items) > 1:
            self._fuse.apply_part(lambda: write(ref, items[: len(items) // 2]))


@dataclass
class IndexedDocument:
    external_id: str
    content: bytes
    last_seen_at: datetime


@dataclass(frozen=True)
class Judgement:
    crawl_id: str
    verdict: str  # "deleted" か "count_mismatch"
    enumerated_count: int
    skipped_ids: tuple[str, ...]
    oversize_ids: tuple[str, ...]
    deleted_ids: tuple[str, ...]


class IndexModel(RecordingIndexerClient):
    """`last-seen`・登録・終了通知で、検索インデックスを実 Indexer と同じように変える。"""

    def __init__(self, now: Callable[[], datetime]) -> None:
        super().__init__()
        self._now = now
        self.index: dict[str, IndexedDocument] = {}
        self.judgements: list[Judgement] = []
        self._started_ats: dict[str, datetime] = {}

    def start_crawl(self, **arguments: Any) -> StartReply:
        reply = super().start_crawl(**arguments)
        if isinstance(reply, Succeeded):
            self._started_ats[arguments["crawl_id"]] = arguments["crawl_started_at"]
        return reply

    def report_last_seen(self, source_id: str, **arguments: Any) -> LastSeenReply:
        reply = super().report_last_seen(source_id, **arguments)
        if not isinstance(reply, LastSeenResults):
            return reply
        entries = []
        for entry in reply.entries:
            stored = self.index.get(entry.document_id)
            if stored is None:
                entries.append(LastSeenEntry(entry.document_id, LastSeenResult.NOT_FOUND))
                continue
            stored.last_seen_at = max(stored.last_seen_at, arguments["crawl_started_at"])
            entries.append(entry)
        return LastSeenResults(entries=tuple(entries))

    def register_documents(
        self, source_id: str, *, documents: Sequence[DocumentToRegister], **arguments: Any
    ) -> BatchReply:
        reply = super().register_documents(source_id, documents=documents, **arguments)
        if not isinstance(reply, BatchResults):
            return reply
        results = []
        for document, result in zip(documents, reply.documents, strict=True):
            if isinstance(result, DocumentRegistered):
                stored = self.index.get(result.document_id)
                change = Change.CREATED
                if stored is not None:
                    is_same = stored.content == document.raw_content
                    change = Change.UNCHANGED if is_same else Change.UPDATED
                self.index[result.document_id] = IndexedDocument(
                    document.external_id, document.raw_content, arguments["crawl_started_at"]
                )
                result = DocumentRegistered(
                    result.external_id, result.document_id, change, result.extract_failed
                )
            results.append(result)
        return BatchResults(documents=tuple(results))

    def finish_crawl(self, crawl_id: str, **arguments: Any) -> FinishReply:
        reply = super().finish_crawl(crawl_id, **arguments)
        is_completed = arguments["outcome"] is FinishOutcome.ENUMERATION_COMPLETED
        if isinstance(reply, Succeeded) and is_completed:
            self.judgements.append(self._judge(crawl_id, arguments))
        return reply

    def _judge(self, crawl_id: str, notice: Mapping[str, Any]) -> Judgement:
        started_at = self._started_ats[crawl_id]
        skipped = tuple(sorted(notice["skipped_document_ids"]))
        oversize = tuple(sorted(notice["oversize_document_ids"]))
        excluded = set(skipped) | set(oversize)
        num_seen = sum(d.last_seen_at >= started_at for d in self.index.values())
        num_missing = sum(i not in self.index for i in excluded)
        deleted: tuple[str, ...] = ()
        verdict = "count_mismatch"
        if notice["enumerated_count"] == num_seen + num_missing:
            verdict = "deleted"
            cutoff = self._now() - timedelta(seconds=TTL_SECONDS)
            deleted = tuple(
                sorted(
                    document_id
                    for document_id, stored in self.index.items()
                    if stored.last_seen_at < cutoff and document_id not in excluded
                )
            )
            for document_id in deleted:
                del self.index[document_id]
        return Judgement(crawl_id, verdict, notice["enumerated_count"], skipped, oversize, deleted)


@dataclass
class World:
    connector_type: ConnectorType
    documents_settings: DocumentsSettings
    connector_key: str = FILE_SYSTEM
    settings: CrawlSettings = SMALL_SETTINGS
    connector_config: dict[str, Any] = field(default_factory=lambda: {"root": "/data"})
    jobs: JobsEnv = field(default_factory=make_env)
    state: MemoryCrawlStateData = field(default_factory=MemoryCrawlStateData)
    fuse: Fuse = field(default_factory=Fuse)
    num_attempts: int = 0

    def __post_init__(self) -> None:
        self.indexer = IndexModel(self.jobs.clock.now)
        self.indexer.behavior = FusedBehavior(self.fuse)
        self.jobs.jobs_repository.behavior = FusedBehavior(self.fuse)
        self.seed_source()

    def seed_source(self) -> None:
        settings = SourceSettingsInput(
            connector_config=self.connector_config,
            ttl=TTL_SECONDS,
            ratio_threshold=0.3,
            min_delete_count=10,
            schedule_cron=None,
        )
        body = build_body(
            SOURCE_ID,
            self.connector_key,
            settings,
            status=SourceStatus.ACTIVE,
            updated_at=self.jobs.clock.now(),
        )
        self.jobs.sources_repository.seed(SOURCE_ID, body)

    def seed_indexed(self, external_id: str, document_id: str) -> None:
        """以前のクロールが登録した文書を置く(期限より前に見たもの)。"""
        last_seen_at = self.jobs.clock.now() - timedelta(days=30)
        self.indexer.index[document_id] = IndexedDocument(external_id, b"old", last_seen_at)

    @property
    def last_job_id(self) -> str:
        return f"job-20261113T000000Z-{self.num_attempts:08d}"

    def job_body(self, job_id: str | None = None) -> dict[str, Any]:
        return self.jobs.job_body(job_id or self.last_job_id)

    def run_attempt(
        self,
        *,
        stop_at: int | None = None,
        partial: bool = False,
        resume: bool = True,
        prepare: Callable[[FusedStore, JobContext], None] | None = None,
        **job_fields: Any,
    ) -> bool:
        """ジョブを 1 つ作って実行する。`ProcessKilled` で止まったら偽。"""
        self.num_attempts += 1
        job_id = self.last_job_id
        record = self.jobs.seed_job(job_id, resume_if_available=resume, **job_fields)
        self.jobs.seed_lock(job_id)
        lock = self.jobs.lock_store.read(SOURCE_ID)
        assert lock is not None
        leased = self.jobs.lock_store.set_lease(
            lock, lease_seconds=HEARTBEAT_SETTINGS.lease_seconds, require_active_lease=False
        )
        assert isinstance(leased, LeaseSet)
        heartbeat = Heartbeat(
            self.jobs.lock_store, self.jobs.clock, HEARTBEAT_SETTINGS, waiter=ManualWaiter()
        )
        heartbeat.start(leased.lock, leased.lease_expires_at)
        context = JobContext(
            record=record,
            job_store=self.jobs.job_store,
            heartbeat=heartbeat,
            cancel_requests=self.jobs.cancel_requests,
            read_maintenance_flag=self.jobs.read_maintenance_flag,
            clock=self.jobs.clock,
            retrier=make_retrier([]),
        )
        store = FusedStore(self.state, self.fuse)
        executor = CrawlExecutor(
            CrawlDependencies(
                source_reader=self.jobs.source_reader,
                connector_registry=ConnectorRegistry({self.connector_key: self.connector_type}),
                indexer_client=self.indexer,
                document_records=DocumentRecords(self.jobs.jobs_repository, self.jobs.clock),
                job_history=JobHistory(self.jobs.jobs_repository),
                crawl_state_store=store,
                clock=self.jobs.clock,
                settings=self.settings,
                documents_settings=self.documents_settings,
            )
        )
        if prepare is not None:
            prepare(store, context)
        self.fuse.arm(stop_at, partial=partial)
        try:
            with suppress(ProcessKilled):
                executor(record, context)
                return True
            return False
        finally:
            self.fuse.arm(None)
            heartbeat.stop()

    def interrupt_for(self, seconds: float = INTERRUPTION_SECONDS) -> None:
        self.jobs.clock.advance(seconds=seconds)

    def cleaner(self) -> CrawlStateCleaner:
        return CrawlStateCleaner(
            store=MemoryCrawlStateStore(self.state),
            clock=self.jobs.clock,
            resume_max_age_seconds=self.settings.crawl_resume_max_age_seconds,
            delete_batch_size=2,
        )

    def has_state(self) -> bool:
        data = self.state
        return bool(data.runs or data.targets or data.documents or data.invalid_documents)

    def document_record_ids(self) -> list[str]:
        return sorted(
            record_id
            for record_id in self.jobs.jobs_repository.record_ids()
            if record_id.startswith(("skip-", "oversize-"))
        )
