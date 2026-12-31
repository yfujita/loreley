"""`CrawlStateStore` のメモリ上の実装(fake)。

`OpenSearchCrawlStateStore` と同じ契約テスト(`tests/crawl_state/test_store_contract.py`)を通す。
記録は `MemoryCrawlStateData` が持ち、`reopen()` でプロセスを作り直した後のストアを再現できる。
割り込みと例外の注入は `behavior`(操作名はメソッド名。`iterate_document_ids` はページごとにも
`ITERATE_PAGE` を通る)。refresh・版の競合・部分失敗は再現しない(OpenSearch 実装の試験で確かめる)。
"""

from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field, replace
from itertools import batched

from loreley_crawler.common.errors import StoreUnavailableError
from loreley_crawler.crawl_state import (
    AddedDocuments,
    CrawlStateStore,
    DocumentOutcome,
    DocumentRecordMissingError,
    DocumentStatus,
    InvalidDocument,
    KnownTarget,
    MalformedRun,
    NewDocument,
    NewTarget,
    PendingDocument,
    PendingTarget,
    RegisteredChange,
    RunRef,
    RunState,
    RunStatus,
    RunTotals,
    StoredRun,
    TakeOrder,
    TargetSettlement,
    TargetStatus,
    merge_settlements,
    require_positive_limit,
)
from tests.fakes.behavior import FakeBehavior

ITERATE_PAGE = "iterate_page"


@dataclass
class _Document:
    document: NewDocument
    status: DocumentStatus = DocumentStatus.PENDING
    change: RegisteredChange | None = None
    extract_failed: bool = False
    is_retry: bool = False


@dataclass
class MemoryCrawlStateData:
    # source_id -> (記録。None は形式を読めない記録, 版)
    runs: dict[str, tuple[RunState | None, int]] = field(default_factory=dict)
    targets: dict[tuple[RunRef, str], TargetSettlement] = field(default_factory=dict)
    documents: dict[tuple[RunRef, str], _Document] = field(default_factory=dict)
    invalid_documents: dict[tuple[RunRef, str], InvalidDocument] = field(default_factory=dict)
    # `skipped` から戻して、まだ確定していない対象。
    retry_targets: set[tuple[RunRef, str]] = field(default_factory=set)
    next_version: int = 0


class MemoryCrawlStateStore(CrawlStateStore):
    def __init__(self, data: MemoryCrawlStateData | None = None, *, page_size: int = 1_000) -> None:
        self.data = data or MemoryCrawlStateData()
        self.behavior = FakeBehavior()
        self._page_size = page_size

    def reopen(self) -> "MemoryCrawlStateStore":
        """同じ記録を読み書きする、別のインスタンス。"""
        return MemoryCrawlStateStore(self.data, page_size=self._page_size)

    def corrupt_run(self, source_id: str) -> None:
        """実行の記録を、形式を読めないものにする。"""
        self.data.runs[source_id] = (None, self._new_version())

    # --- 実行 ---

    def load_run(self, source_id: str) -> StoredRun | MalformedRun | None:
        self.behavior.enter("load_run")
        return self._load(source_id)

    def list_runs(self) -> list[StoredRun]:
        self.behavior.enter("list_runs")
        return [
            StoredRun(state, version)
            for _, (state, version) in sorted(self.data.runs.items())
            if state is not None
        ]

    def save_run(self, state: RunState, *, expected: StoredRun | MalformedRun | None) -> StoredRun:
        self.behavior.enter("save_run")
        source_id = state.ref.source_id
        current = self.data.runs.get(source_id)
        current_version = current[1] if current is not None else None
        expected_version = expected.version if expected is not None else None
        if current_version != expected_version:
            if current is not None and current[0] == state:
                return StoredRun(state, current[1])
            raise StoreUnavailableError("conflict")
        version = self._new_version()
        self.data.runs[source_id] = (state, version)
        return StoredRun(state, version)

    def remove_run(self, run: StoredRun) -> None:
        self.behavior.enter("remove_run")
        source_id = run.state.ref.source_id
        current = self.data.runs.get(source_id)
        if current is None:
            return
        if current[1] != run.version:
            raise StoreUnavailableError("conflict")
        del self.data.runs[source_id]

    # --- 探索対象 ---

    def add_targets(self, ref: RunRef, targets: Sequence[NewTarget]) -> dict[str, PendingTarget]:
        self.behavior.enter("add_targets")
        for target in targets:
            self.data.targets.setdefault(
                (ref, target.key),
                TargetSettlement(
                    key=target.key,
                    seq=target.seq,
                    status=TargetStatus.PENDING,
                    visited=False,
                    failure=None,
                    counted=False,
                    secret_url_excluded_count=0,
                ),
            )
        return {
            target.key: self._pending_target(ref, target.key)
            for target in targets
            if self.data.targets[(ref, target.key)].status is TargetStatus.PENDING
        }

    def find_target(self, ref: RunRef, key: str) -> KnownTarget | None:
        self.behavior.enter("find_target")
        target = self.data.targets.get((ref, key))
        if target is None:
            return None
        return KnownTarget(status=target.status, visited=target.visited, failure=target.failure)

    def settle_targets(self, ref: RunRef, settlements: Sequence[TargetSettlement]) -> None:
        self.behavior.enter("settle_targets")
        for settlement in settlements:
            current = self.data.targets.get((ref, settlement.key))
            if current is None:
                settled = settlement
            elif current.status is TargetStatus.PENDING:
                settled = replace(settlement, seq=current.seq)
            else:
                settled = merge_settlements(current, settlement)
            self.data.targets[(ref, settlement.key)] = settled
            self.data.retry_targets.discard((ref, settlement.key))

    def take_pending_targets(
        self, ref: RunRef, *, limit: int, order: TakeOrder
    ) -> list[PendingTarget]:
        self.behavior.enter("take_pending_targets")
        require_positive_limit(limit)
        pending = sorted(
            (
                target
                for (target_ref, _), target in self.data.targets.items()
                if target_ref == ref and target.status is TargetStatus.PENDING
            ),
            key=lambda target: target.seq,
            reverse=order is TakeOrder.NEWEST_FIRST,
        )
        return [self._pending_target(ref, target.key) for target in pending[:limit]]

    # --- 文書 ---

    def add_documents(self, ref: RunRef, documents: Sequence[NewDocument]) -> AddedDocuments:
        self.behavior.enter("add_documents")
        added_ids: set[str] = set()
        collided: NewDocument | None = None
        for document in documents:
            key = (ref, document.document_id)
            stored = self.data.documents.get(key)
            if stored is None:
                self.data.documents[key] = _Document(document)
                added_ids.add(document.document_id)
            elif stored.document.external_id != document.external_id:
                collided = collided or document
            elif stored.document.seq == document.seq:
                added_ids.add(document.document_id)
        return AddedDocuments(added_count=len(added_ids), collided=collided)

    def add_invalid_documents(self, ref: RunRef, documents: Sequence[InvalidDocument]) -> None:
        self.behavior.enter("add_invalid_documents")
        for document in documents:
            self.data.invalid_documents.setdefault((ref, document.external_id), document)

    def settle_documents(self, ref: RunRef, outcomes: Sequence[DocumentOutcome]) -> None:
        self.behavior.enter("settle_documents")
        if any((ref, outcome.document_id) not in self.data.documents for outcome in outcomes):
            raise DocumentRecordMissingError()
        for outcome in outcomes:
            stored = self.data.documents[(ref, outcome.document_id)]
            is_registered = outcome.status is DocumentStatus.REGISTERED
            self.data.documents[(ref, outcome.document_id)] = _Document(
                stored.document,
                status=outcome.status,
                change=outcome.change if is_registered else None,
                extract_failed=is_registered and outcome.extract_failed,
            )

    def take_pending_documents(self, ref: RunRef, *, limit: int) -> list[PendingDocument]:
        self.behavior.enter("take_pending_documents")
        require_positive_limit(limit)
        return [
            PendingDocument(**vars(stored.document), is_retry=stored.is_retry)
            for stored in self._documents_of(ref, DocumentStatus.PENDING)[:limit]
        ]

    def find_document_statuses(
        self, ref: RunRef, document_ids: Sequence[str]
    ) -> dict[str, DocumentStatus]:
        self.behavior.enter("find_document_statuses")
        return {
            document_id: self.data.documents[(ref, document_id)].status
            for document_id in document_ids
            if (ref, document_id) in self.data.documents
        }

    def iterate_document_ids(self, ref: RunRef, status: DocumentStatus) -> Iterator[list[str]]:
        if status is DocumentStatus.INVALID:
            raise ValueError("invalid documents have no document_id")
        self.behavior.enter("iterate_document_ids")
        # 走査を始めた時点の一覧を返す(PIT と同じ)。
        document_ids = [stored.document.document_id for stored in self._documents_of(ref, status)]
        for page in batched(document_ids, self._page_size):
            self.behavior.enter(ITERATE_PAGE)
            yield list(page)

    def list_invalid_documents(self, ref: RunRef, *, limit: int) -> list[InvalidDocument]:
        self.behavior.enter("list_invalid_documents")
        require_positive_limit(limit)
        invalid = [
            document
            for (document_ref, _), document in self.data.invalid_documents.items()
            if document_ref == ref
        ]
        return sorted(invalid, key=lambda document: document.seq)[:limit]

    # --- 再開・集計・削除 ---

    def return_skipped_to_pending(self, ref: RunRef, *, limit: int) -> int:
        self.behavior.enter("return_skipped_to_pending")
        require_positive_limit(limit)
        targets = [
            (key, target)
            for key, target in self.data.targets.items()
            if key[0] == ref and target.status is TargetStatus.SKIPPED
        ][:limit]
        for key, target in targets:
            self.data.targets[key] = replace(
                target,
                status=TargetStatus.PENDING,
                visited=False,
                failure=None,
                counted=False,
                secret_url_excluded_count=0,
            )
            self.data.retry_targets.add(key)
        documents = self._documents_of(ref, DocumentStatus.SKIPPED)[: limit - len(targets)]
        for stored in documents:
            stored.status = DocumentStatus.PENDING
            stored.is_retry = True
        return len(targets) + len(documents)

    def summarize(self, ref: RunRef) -> RunTotals:
        self.behavior.enter("summarize")
        targets = [t for (r, _), t in self.data.targets.items() if r == ref]
        documents = [d for (r, _), d in self.data.documents.items() if r == ref]
        invalid = [d for (r, _), d in self.data.invalid_documents.items() if r == ref]
        sequences = [t.seq for t in targets] + [d.document.seq for d in documents]
        sequences += [d.seq for d in invalid]

        def count_status(status: DocumentStatus) -> int:
            return sum(d.status is status for d in documents)

        def count_change(change: RegisteredChange) -> int:
            return sum(d.change is change for d in documents)

        return RunTotals(
            pending_targets=sum(t.status is TargetStatus.PENDING for t in targets),
            # 印は確定で消えるので、残っている印は未処理の対象のもの。
            pending_retry_targets=sum(r == ref for r, _ in self.data.retry_targets),
            counted_targets=sum(t.counted for t in targets),
            secret_url_excluded_count=sum(t.secret_url_excluded_count for t in targets),
            pending_documents=count_status(DocumentStatus.PENDING),
            created=count_change(RegisteredChange.CREATED),
            updated=count_change(RegisteredChange.UPDATED),
            unchanged=count_change(RegisteredChange.UNCHANGED),
            extract_failed=sum(d.extract_failed for d in documents),
            skipped=count_status(DocumentStatus.SKIPPED),
            oversize=count_status(DocumentStatus.OVERSIZE),
            invalid=len(invalid),
            max_seq=max(sequences, default=0),
        )

    def delete_unreferenced_items(self, *, limit: int) -> int:
        self.behavior.enter("delete_unreferenced_items")
        require_positive_limit(limit)
        active_run_ids = {
            state.ref.run_id
            for state, _ in self.data.runs.values()
            if state is not None and state.status is RunStatus.ACTIVE
        }
        return self._delete_items(lambda ref: ref.run_id not in active_run_ids, limit)

    def delete_source(self, source_id: str, *, limit: int) -> int:
        self.behavior.enter("delete_source")
        require_positive_limit(limit)
        self.data.runs.pop(source_id, None)
        return self._delete_items(lambda ref: ref.source_id == source_id, limit)

    # --- 内部 ---

    def _pending_target(self, ref: RunRef, key: str) -> PendingTarget:
        return PendingTarget(key, is_retry=(ref, key) in self.data.retry_targets)

    def _load(self, source_id: str) -> StoredRun | MalformedRun | None:
        current = self.data.runs.get(source_id)
        if current is None:
            return None
        state, version = current
        return StoredRun(state, version) if state is not None else MalformedRun(version)

    def _new_version(self) -> int:
        self.data.next_version += 1
        return self.data.next_version

    def _documents_of(self, ref: RunRef, status: DocumentStatus) -> list[_Document]:
        matching = [
            stored
            for (document_ref, _), stored in self.data.documents.items()
            if document_ref == ref and stored.status is status
        ]
        return sorted(matching, key=lambda s: (s.document.seq, s.document.document_id))

    def _delete_items(self, is_target: Callable[[RunRef], bool], limit: int) -> int:
        items = [
            (records, key)
            for records in (self.data.targets, self.data.documents, self.data.invalid_documents)
            for key in records
            if is_target(key[0])
        ][:limit]
        for records, key in items:
            del records[key]
            self.data.retry_targets.discard(key)
        return len(items)
