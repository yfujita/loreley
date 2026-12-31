"""クロール状態ストアの試験で使う値の組み立て。"""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from loreley_crawler.crawl_state import (
    STATE_FORMAT_VERSION,
    Compatibility,
    CrawlStateStore,
    DocumentOutcome,
    DocumentStatus,
    InvalidDocument,
    NewDocument,
    NewTarget,
    RegisteredChange,
    RunRef,
    RunState,
    RunStatus,
    StoredRun,
    TargetSettlement,
    TargetStatus,
)

REF = RunRef(source_id="s1", run_id="run-a")
OTHER_RUN = RunRef(source_id="s1", run_id="run-b")
OTHER_SOURCE = RunRef(source_id="s2", run_id="run-c")

# 名前に使えないバイトを持つファイルは、Python では孤立サロゲートになる。
SURROGATE_TEXT = "dir/\udc80\udcff 名前.txt"

STARTED_AT = datetime(2026, 12, 31, 1, 2, 3, 456000, tzinfo=UTC)


def run_state(
    ref: RunRef = REF,
    *,
    job_id: str | None = None,
    attempt: int = 1,
    status: RunStatus = RunStatus.ACTIVE,
    unresumable_reason: str | None = None,
    updated_at: datetime = STARTED_AT + timedelta(minutes=5),
    expected_enumerated_count: int = 0,
) -> RunState:
    return RunState(
        ref=ref,
        job_id=job_id or ref.run_id,
        attempt=attempt,
        status=status,
        unresumable_reason=unresumable_reason,
        compatibility=Compatibility(
            format_version=STATE_FORMAT_VERSION,
            connector_type="file_system",
            connector_config_digest="0" * 64,
            force_delete=False,
            rewrite_mode=True,
            max_raw_bytes=20 * 1024 * 1024,
        ),
        started_at=STARTED_AT,
        updated_at=updated_at,
        expected_enumerated_count=expected_enumerated_count,
    )


def save_new_run(store: CrawlStateStore, ref: RunRef = REF, **changes: object) -> StoredRun:
    return store.save_run(run_state(ref, **changes), expected=store.load_run(ref.source_id))


def new_targets(keys: Sequence[str], *, first_seq: int = 1) -> list[NewTarget]:
    return [NewTarget(key, seq) for seq, key in enumerate(keys, start=first_seq)]


def settlement(
    key: str,
    *,
    seq: int = 1,
    status: TargetStatus = TargetStatus.DONE,
    visited: bool = False,
    failure: str | None = None,
    counted: bool = False,
    secret_url_excluded_count: int = 0,
) -> TargetSettlement:
    return TargetSettlement(key, seq, status, visited, failure, counted, secret_url_excluded_count)


def new_document(
    document_id: str,
    *,
    seq: int = 1,
    external_id: str | None = None,
    size_hint: int | None = 10,
    display_name: str | None = None,
) -> NewDocument:
    external = external_id if external_id is not None else f"{document_id}.txt"
    return NewDocument(
        document_id=document_id,
        external_id=external,
        locator=f"/root/{external}",
        size_hint=size_hint,
        display_name=display_name,
        seq=seq,
    )


def new_documents(document_ids: Sequence[str], *, first_seq: int = 1) -> list[NewDocument]:
    return [
        new_document(document_id, seq=seq)
        for seq, document_id in enumerate(document_ids, start=first_seq)
    ]


def invalid_document(external_id: str, *, seq: int = 1) -> InvalidDocument:
    return InvalidDocument(
        external_id=external_id,
        display_external_id="表示形",
        error_message="external_id が規則に違反している: 空",
        seq=seq,
    )


def registered(
    document_id: str,
    change: RegisteredChange = RegisteredChange.CREATED,
    *,
    extract_failed: bool = False,
) -> DocumentOutcome:
    return DocumentOutcome(document_id, DocumentStatus.REGISTERED, change, extract_failed)


def document_ids_of(store: CrawlStateStore, ref: RunRef, status: DocumentStatus) -> list[str]:
    return [document_id for page in store.iterate_document_ids(ref, status) for document_id in page]
