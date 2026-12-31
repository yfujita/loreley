"""`CrawlStateStore` の OpenSearch 実装(module 4.8。crawl-state の 3.4)。

索引は `refresh_interval: -1` で、`opensearch-init` が作る。
- ID の読み取り(`GET`・`_mget`)は realtime なので、refresh なしで最新になる。
- 検索・集計は、書き込み・削除の後、または前のプロセスの書き込みがありうるとき(インスタンスを
  作った直後)だけ、先に refresh する。
- 書き込みは `create` か版条件つき `index` だけを使う(`update`・`delete_by_query` は使わない)。
"""

from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import batched
from typing import Any

from opensearchpy import OpenSearch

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
from loreley_crawler.infrastructure.opensearch import crawl_state_records as records
from loreley_crawler.infrastructure.opensearch.bulk_delete import delete_ids_in_bulk
from loreley_crawler.infrastructure.opensearch.bulk_write import (
    CreateAction,
    ReplaceAction,
    WriteAction,
    write_in_bulk,
)
from loreley_crawler.infrastructure.opensearch.client_calls import (
    STRICT_SEARCH_PARAMS,
    create_record,
    delete_record,
    ensure_search_complete,
    fetch_record,
    replace_record,
    run_query,
    to_record,
)
from loreley_crawler.infrastructure.opensearch.queries import (
    FieldValue,
    RecordFilter,
    SortKey,
)
from loreley_crawler.infrastructure.opensearch.query_builder import build_record_query, build_sort
from loreley_crawler.infrastructure.opensearch.repository import LIST_MAX_SIZE
from loreley_crawler.infrastructure.opensearch.results import (
    Deleted,
    NotFound,
    StoredRecord,
    Written,
)
from loreley_crawler.infrastructure.opensearch.scan import scan_records
from loreley_crawler.infrastructure.opensearch.settings import RepositorySettings

# 版の競合が続くときに、読み直して書き直す回数(crawl-state の 3.4)。
MAX_WRITE_ROUNDS = 3
# 掃除で 1 回に数える実行の数の上限。実行はソースごとに高々数件なので、実際には届かない。
MAX_RUN_IDS = 10_000

# 今の内容(記録がなければ None)から、書くべき内容を返す。書く必要がなければ None。
DesiredSource = Callable[[str, Mapping[str, Any] | None], Mapping[str, Any] | None]


@dataclass(frozen=True)
class _Version:
    seq_no: int
    primary_term: int


class OpenSearchCrawlStateStore(CrawlStateStore):
    def __init__(
        self,
        client: OpenSearch,
        index_name: str,
        *,
        write_batch_size: int,
        settings: RepositorySettings | None = None,
    ) -> None:
        if write_batch_size < 1:
            raise ValueError("write_batch_size must be at least 1")
        self._client = client
        self._index_name = index_name
        self._write_batch_size = write_batch_size
        self._settings = settings or RepositorySettings()
        # 前のプロセスの書き込みが未 refresh で残っているかもしれないので、最初は必要とする。
        self._needs_refresh = True

    # --- 実行 ---

    def load_run(self, source_id: str) -> StoredRun | MalformedRun | None:
        record = fetch_record(self._client, self._index_name, records.run_record_id(source_id))
        return _to_run(record) if record is not None else None

    def list_runs(self) -> list[StoredRun]:
        runs = [
            _to_run(record)
            for page in self._scan_pages(
                RecordFilter(equals={"record_type": records.RUN_RECORD}), [SortKey("source_id")]
            )
            for record in page
        ]
        return [run for run in runs if isinstance(run, StoredRun)]

    def save_run(self, state: RunState, *, expected: StoredRun | MalformedRun | None) -> StoredRun:
        record_id = records.run_record_id(state.ref.source_id)
        source = records.run_source(state)
        self._needs_refresh = True
        if expected is None:
            outcome = create_record(self._client, self._index_name, record_id, source)
        else:
            version = _version_of(expected)
            outcome = replace_record(
                self._client,
                self._index_name,
                record_id,
                source,
                seq_no=version.seq_no,
                primary_term=version.primary_term,
            )
        if isinstance(outcome, Written):
            return StoredRun(state, _Version(outcome.seq_no, outcome.primary_term))
        # 応答を失った自分の書き込みなら、内容が一致する。
        current = self.load_run(state.ref.source_id)
        if isinstance(current, StoredRun) and current.state == state:
            return current
        raise StoreUnavailableError("conflict")

    def remove_run(self, run: StoredRun) -> None:
        source_id = run.state.ref.source_id
        version = _version_of(run)
        self._needs_refresh = True
        outcome = delete_record(
            self._client,
            self._index_name,
            records.run_record_id(source_id),
            seq_no=version.seq_no,
            primary_term=version.primary_term,
        )
        if isinstance(outcome, Deleted | NotFound):
            return
        # 版の条件が外れた(実 OpenSearch は、記録がないときも 409 を返す)。
        if self.load_run(source_id) is not None:
            raise StoreUnavailableError("conflict")

    # --- 探索対象 ---

    def add_targets(self, ref: RunRef, targets: Sequence[NewTarget]) -> dict[str, PendingTarget]:
        targets_by_id: dict[str, NewTarget] = {}
        for target in targets:
            targets_by_id.setdefault(records.target_record_id(ref.run_id, target.key), target)
        conflicted = self._write(
            [
                CreateAction(record_id, records.pending_target_source(ref, target.key, target.seq))
                for record_id, target in targets_by_id.items()
            ]
        )
        existing = self._fetch_existing(conflicted)
        pending = {
            target.key: PendingTarget(target.key)
            for record_id, target in targets_by_id.items()
            if record_id not in conflicted
        }
        for record in existing.values():
            if record.source["status"] == TargetStatus.PENDING:
                known = records.pending_target_of(record.source)
                pending[known.key] = known
        return pending

    def find_target(self, ref: RunRef, key: str) -> KnownTarget | None:
        record_id = records.target_record_id(ref.run_id, key)
        record = fetch_record(self._client, self._index_name, record_id)
        return records.known_target_of(record.source) if record is not None else None

    def settle_targets(self, ref: RunRef, settlements: Sequence[TargetSettlement]) -> None:
        settlements_by_id: dict[str, TargetSettlement] = {}
        for settlement in settlements:
            record_id = records.target_record_id(ref.run_id, settlement.key)
            earlier = settlements_by_id.get(record_id)
            settlements_by_id[record_id] = (
                settlement if earlier is None else merge_settlements(earlier, settlement)
            )

        def desired(record_id: str, current: Mapping[str, Any] | None) -> Mapping[str, Any] | None:
            settlement = settlements_by_id[record_id]
            if current is None:
                return records.settled_target_source(ref, settlement)
            if current["status"] == TargetStatus.PENDING:
                return records.settled_target_source(ref, replace(settlement, seq=current["seq"]))
            stored = records.settlement_of(current)
            merged = merge_settlements(stored, settlement)
            return None if merged == stored else records.settled_target_source(ref, merged)

        self._update_records(list(settlements_by_id), desired)

    def take_pending_targets(
        self, ref: RunRef, *, limit: int, order: TakeOrder
    ) -> list[PendingTarget]:
        hits = self._search_records(
            _run_items_filter(ref, records.TARGET_RECORD, status=TargetStatus.PENDING),
            [SortKey("seq", descending=order is TakeOrder.NEWEST_FIRST)],
            limit,
        )
        return [records.pending_target_of(hit.source) for hit in hits]

    # --- 文書 ---

    def add_documents(self, ref: RunRef, documents: Sequence[NewDocument]) -> AddedDocuments:
        def record_id_of(document: NewDocument) -> str:
            return records.document_record_id(ref.run_id, document.document_id)

        first_by_id: dict[str, NewDocument] = {}
        for document in documents:
            first_by_id.setdefault(record_id_of(document), document)
        conflicted = self._write(
            [
                CreateAction(record_id, records.pending_document_source(ref, document))
                for record_id, document in first_by_id.items()
            ]
        )
        added_ids = set(first_by_id) - conflicted
        stored_external_ids = {
            record_id: document.external_id for record_id, document in first_by_id.items()
        }
        for record_id, record in self._fetch_existing(conflicted).items():
            external_id = records.decode_text(record.source["external_id"])
            stored_external_ids[record_id] = external_id
            document = first_by_id[record_id]
            # `seq` も同じなら、応答を失った自分の書き込み。
            if record.source["seq"] == document.seq and external_id == document.external_id:
                added_ids.add(record_id)
        collided = next(
            (
                document
                for document in documents
                if document.external_id != stored_external_ids[record_id_of(document)]
            ),
            None,
        )
        return AddedDocuments(added_count=len(added_ids), collided=collided)

    def add_invalid_documents(self, ref: RunRef, documents: Sequence[InvalidDocument]) -> None:
        documents_by_id: dict[str, InvalidDocument] = {}
        for document in documents:
            record_id = records.invalid_record_id(ref.run_id, document.external_id)
            documents_by_id.setdefault(record_id, document)
        self._write(
            [
                CreateAction(record_id, records.invalid_document_source(ref, document))
                for record_id, document in documents_by_id.items()
            ]
        )

    def settle_documents(self, ref: RunRef, outcomes: Sequence[DocumentOutcome]) -> None:
        outcomes_by_id = {
            records.document_record_id(ref.run_id, outcome.document_id): outcome
            for outcome in outcomes
        }

        def desired(record_id: str, current: Mapping[str, Any] | None) -> Mapping[str, Any] | None:
            if current is None:
                raise DocumentRecordMissingError()
            applied = records.apply_outcome(current, outcomes_by_id[record_id])
            return None if applied == current else applied

        self._update_records(list(outcomes_by_id), desired)

    def take_pending_documents(self, ref: RunRef, *, limit: int) -> list[PendingDocument]:
        hits = self._search_records(
            _run_items_filter(ref, records.DOCUMENT_RECORD, status=DocumentStatus.PENDING),
            [SortKey("seq")],
            limit,
        )
        return [records.pending_document_of(hit.source) for hit in hits]

    def find_document_statuses(
        self, ref: RunRef, document_ids: Sequence[str]
    ) -> dict[str, DocumentStatus]:
        document_ids_by_record_id = {
            records.document_record_id(ref.run_id, document_id): document_id
            for document_id in document_ids
        }
        found = self._fetch_many(list(document_ids_by_record_id))
        return {
            document_ids_by_record_id[record_id]: DocumentStatus(record.source["status"])
            for record_id, record in found.items()
        }

    def iterate_document_ids(self, ref: RunRef, status: DocumentStatus) -> Iterator[list[str]]:
        if status is DocumentStatus.INVALID:
            raise ValueError("invalid documents have no document_id")
        record_filter = _run_items_filter(ref, records.DOCUMENT_RECORD, status=status)
        sort = [SortKey("seq"), SortKey("document_id")]
        last_position: list[Any] | None = None
        while True:
            has_progressed = False
            try:
                for page in self._scan_pages(record_filter, sort, search_after=last_position):
                    yield [record.source["document_id"] for record in page]
                    last_position = [page[-1].source["seq"], page[-1].source["document_id"]]
                    has_progressed = True
                return
            except StoreUnavailableError as error:
                # 呼び出し側がページの処理(`last-seen` の送り直し)に時間をかけると、PIT が期限切れ
                # になる。先頭からやり直すと同じ場所で切れ続けるので、返し終えた位置から開き直す。
                if error.reason != "pit_expired" or not has_progressed:
                    raise

    def list_invalid_documents(self, ref: RunRef, *, limit: int) -> list[InvalidDocument]:
        hits = self._search_records(
            _run_items_filter(ref, records.DOCUMENT_RECORD, status=DocumentStatus.INVALID),
            [SortKey("seq")],
            limit,
        )
        return [records.invalid_document_of(hit.source) for hit in hits]

    # --- 再開・集計・削除 ---

    def return_skipped_to_pending(self, ref: RunRef, *, limit: int) -> int:
        hits = self._search_records(
            RecordFilter(
                equals={
                    "source_id": ref.source_id,
                    "run_id": ref.run_id,
                    "status": TargetStatus.SKIPPED.value,
                },
                one_of={"record_type": records.ITEM_RECORD_TYPES},
            ),
            [SortKey("seq")],
            limit,
        )

        def desired(record_id: str, current: Mapping[str, Any] | None) -> Mapping[str, Any] | None:
            if current is None or current["status"] != TargetStatus.SKIPPED:
                return None
            return records.reset_to_pending(current)

        self._update_records([hit.id for hit in hits], desired)
        return len(hits)

    def summarize(self, ref: RunRef) -> RunTotals:
        def count_query(record_type: str, field: str, value: FieldValue) -> dict[str, Any]:
            return build_record_query(
                RecordFilter(equals={"record_type": record_type, field: value})
            )

        target, document = records.TARGET_RECORD, records.DOCUMENT_RECORD
        # キーは `RunTotals` の項目名。
        count_queries = {
            "pending_targets": count_query(target, "status", TargetStatus.PENDING.value),
            "pending_retry_targets": build_record_query(
                RecordFilter(
                    equals={
                        "record_type": target,
                        "status": TargetStatus.PENDING.value,
                        "is_retry": True,
                    }
                )
            ),
            "counted_targets": count_query(target, "counted", True),
            "pending_documents": count_query(document, "status", DocumentStatus.PENDING.value),
            "created": count_query(document, "change", RegisteredChange.CREATED.value),
            "updated": count_query(document, "change", RegisteredChange.UPDATED.value),
            "unchanged": count_query(document, "change", RegisteredChange.UNCHANGED.value),
            "extract_failed": count_query(document, "extract_failed", True),
            "skipped": count_query(document, "status", DocumentStatus.SKIPPED.value),
            "oversize": count_query(document, "status", DocumentStatus.OVERSIZE.value),
            "invalid": count_query(document, "status", DocumentStatus.INVALID.value),
        }
        response = self._search(
            {
                "query": build_record_query(
                    RecordFilter(
                        equals={"source_id": ref.source_id, "run_id": ref.run_id},
                        one_of={"record_type": records.ITEM_RECORD_TYPES},
                    )
                ),
                "size": 0,
                "track_total_hits": True,
                "aggs": {
                    "counts": {"filters": {"filters": count_queries}},
                    "secret_url_excluded_count": {"sum": {"field": "secret_url_excluded_count"}},
                    "max_seq": {"max": {"field": "seq"}},
                },
            }
        )
        aggregations = response["aggregations"]
        counts = {
            name: bucket["doc_count"] for name, bucket in aggregations["counts"]["buckets"].items()
        }
        max_seq = aggregations["max_seq"]["value"]
        return RunTotals(
            **counts,
            secret_url_excluded_count=int(aggregations["secret_url_excluded_count"]["value"]),
            max_seq=int(max_seq) if max_seq is not None else 0,
        )

    def delete_unreferenced_items(self, *, limit: int) -> int:
        require_positive_limit(limit)
        response = self._search(
            {
                "query": build_record_query(
                    RecordFilter(one_of={"record_type": records.ITEM_RECORD_TYPES})
                ),
                "size": 0,
                "track_total_hits": True,
                "aggs": {"run_ids": {"terms": {"field": "run_id", "size": MAX_RUN_IDS}}},
            }
        )
        present_run_ids = {
            bucket["key"] for bucket in response["aggregations"]["run_ids"]["buckets"]
        }
        # 実行の記録は対象・文書より先に書くので、この順に読めば、作ったばかりの実行を
        # 「参照されていない」と誤らない(crawl-state の 3.4)。
        active_run_ids = {
            run.state.ref.run_id for run in self.list_runs() if run.state.status is RunStatus.ACTIVE
        }
        unreferenced_run_ids = sorted(present_run_ids - active_run_ids)
        if not unreferenced_run_ids:
            return 0
        hits = self._search_records(
            RecordFilter(
                one_of={
                    "record_type": records.ITEM_RECORD_TYPES,
                    "run_id": unreferenced_run_ids,
                }
            ),
            [SortKey("seq")],
            limit,
        )
        return self._delete_records([hit.id for hit in hits])

    def delete_source(self, source_id: str, *, limit: int) -> int:
        require_positive_limit(limit)
        # 実行の記録を先に消せなければ、例外でここで止まる。対象・文書が欠けた `active` な実行を
        # 残さないため。
        self._delete_records([records.run_record_id(source_id)])
        hits = self._search_records(
            RecordFilter(
                equals={"source_id": source_id},
                one_of={"record_type": records.ITEM_RECORD_TYPES},
            ),
            [SortKey("seq")],
            limit,
        )
        return self._delete_records([hit.id for hit in hits])

    # --- 書き込み ---

    def _write(self, actions: Sequence[WriteAction]) -> set[str]:
        """分割して Bulk で送り、409 になった ID を返す。"""
        conflicted: set[str] = set()
        for batch in batched(actions, self._write_batch_size):
            self._needs_refresh = True
            conflicted |= write_in_bulk(self._client, self._index_name, batch)
        return conflicted

    def _update_records(self, record_ids: Sequence[str], desired: DesiredSource) -> None:
        """今の内容と版を読み、`create` か版条件つき `index` で書く。競合した記録だけ読み直す。"""
        pending_ids = list(record_ids)
        for _ in range(MAX_WRITE_ROUNDS):
            conflicted: set[str] = set()
            for batch in batched(pending_ids, self._write_batch_size):
                current = self._fetch_many(batch)
                actions: list[WriteAction] = []
                for record_id in batch:
                    record = current.get(record_id)
                    source = desired(record_id, record.source if record is not None else None)
                    if source is None:
                        continue
                    if record is None:
                        actions.append(CreateAction(record_id, source))
                    else:
                        actions.append(
                            ReplaceAction(record_id, source, record.seq_no, record.primary_term)
                        )
                conflicted |= self._write(actions)
            if not conflicted:
                return
            pending_ids = [record_id for record_id in pending_ids if record_id in conflicted]
        raise StoreUnavailableError("conflict")

    def _delete_records(self, record_ids: Sequence[str]) -> int:
        if not record_ids:
            return 0
        self._needs_refresh = True
        result = delete_ids_in_bulk(self._client, self._index_name, record_ids, self._settings)
        if result.failed_ids:
            raise StoreUnavailableError("bulk_incomplete")
        return len(record_ids)

    # --- 読み取り ---

    def _fetch_many(self, record_ids: Sequence[str]) -> dict[str, StoredRecord]:
        """ID で読む(realtime)。存在しない ID は結果に入れない。"""
        found: dict[str, StoredRecord] = {}
        for batch in batched(record_ids, self._write_batch_size):
            response = run_query(
                lambda batch=batch: self._client.mget(
                    body={"ids": list(batch)}, index=self._index_name
                )
            )
            for document in response["docs"]:
                # 項目ごとの失敗は「存在しない」ではない。
                if "error" in document:
                    raise StoreUnavailableError("mget_incomplete")
                if document["found"]:
                    found[document["_id"]] = to_record(document["_id"], document)
        return found

    def _fetch_existing(self, record_ids: set[str]) -> dict[str, StoredRecord]:
        """`create` が 409 になった記録を読む。読めなければ例外。"""
        found = self._fetch_many(sorted(record_ids))
        if len(found) != len(record_ids):
            raise StoreUnavailableError("conflict")
        return found

    def _refresh_if_needed(self) -> None:
        if not self._needs_refresh:
            return
        response = run_query(lambda: self._client.indices.refresh(index=self._index_name))
        shards = response.get("_shards", {})
        # primary が割り当てられていないと、`failed` が 0 のまま何も反映されないことがあるので、
        # `successful` も確かめる(`client_calls.refresh_index` は `failed` だけを見る)。
        if shards.get("failed") != 0 or shards.get("successful") != shards.get("total"):
            raise StoreUnavailableError("refresh_incomplete")
        self._needs_refresh = False

    def _search(self, body: Mapping[str, Any]) -> dict[str, Any]:
        self._refresh_if_needed()
        response = run_query(
            lambda: self._client.search(
                index=self._index_name, body=dict(body), params=dict(STRICT_SEARCH_PARAMS)
            )
        )
        ensure_search_complete(response)
        return response

    def _search_records(
        self, record_filter: RecordFilter, sort: Sequence[SortKey], limit: int
    ) -> list[StoredRecord]:
        require_positive_limit(limit)
        response = self._search(
            {
                "query": build_record_query(record_filter),
                "sort": build_sort(sort),
                "size": min(limit, LIST_MAX_SIZE),
                "seq_no_primary_term": True,
            }
        )
        return [to_record(hit["_id"], hit) for hit in response["hits"]["hits"]]

    def _scan_pages(
        self,
        record_filter: RecordFilter,
        sort: Sequence[SortKey],
        *,
        search_after: Sequence[Any] | None = None,
    ) -> Iterator[list[StoredRecord]]:
        self._refresh_if_needed()
        with scan_records(
            self._client,
            self._index_name,
            record_filter,
            sort,
            self._settings,
            search_after=search_after,
        ) as pages:
            yield from pages


def _to_run(record: StoredRecord) -> StoredRun | MalformedRun:
    version = _Version(record.seq_no, record.primary_term)
    try:
        state = records.parse_run_state(record.source)
    except (KeyError, TypeError, ValueError):
        return MalformedRun(version)
    return StoredRun(state, version)


def _version_of(run: StoredRun | MalformedRun) -> _Version:
    if not isinstance(run.version, _Version):
        raise TypeError("the run was not read from this store")
    return run.version


def _run_items_filter(
    ref: RunRef, record_type: str, *, status: TargetStatus | DocumentStatus
) -> RecordFilter:
    return RecordFilter(
        equals={
            "source_id": ref.source_id,
            "run_id": ref.run_id,
            "record_type": record_type,
            "status": status.value,
        }
    )
