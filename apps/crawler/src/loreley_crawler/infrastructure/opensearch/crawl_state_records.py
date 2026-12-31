"""クロール状態の記録の ID と、型との相互の変換(`loreley-crawl-state` スキーマの 3章・4章)。

I/O を持たない。値のない項目は保存しない。
"""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from loreley_crawler.common.timestamps import format_instant, parse_instant
from loreley_crawler.crawl_state import (
    Compatibility,
    DocumentOutcome,
    DocumentStatus,
    InvalidDocument,
    KnownTarget,
    NewDocument,
    PendingDocument,
    PendingTarget,
    RunRef,
    RunState,
    RunStatus,
    TargetSettlement,
    TargetStatus,
)

RUN_RECORD = "run"
TARGET_RECORD = "target"
DOCUMENT_RECORD = "document"
ITEM_RECORD_TYPES = (TARGET_RECORD, DOCUMENT_RECORD)


# --- ID ---


def run_record_id(source_id: str) -> str:
    return f"run-{source_id}"


def target_record_id(run_id: str, key: str) -> str:
    return f"target-{_hash_in_run(run_id, key)}"


def document_record_id(run_id: str, document_id: str) -> str:
    return f"document-{_hash_in_run(run_id, document_id)}"


def invalid_record_id(run_id: str, external_id: str) -> str:
    return f"invalid-{_hash_in_run(run_id, external_id)}"


def _hash_in_run(run_id: str, value: str) -> str:
    # `value` は FS の孤立サロゲートを含みうるので、`surrogatepass` で(単射に)バイト列にする。
    return hashlib.sha256(f"{run_id}\0{value}".encode("utf-8", "surrogatepass")).hexdigest()


# --- 孤立サロゲートを含みうる値 ---


def encode_text(value: str) -> str:
    """ASCII の JSON 文字列にする。そのままでは OpenSearch に送れない値があるため。"""
    return json.dumps(value, ensure_ascii=True)


def decode_text(encoded: str) -> str:
    return json.loads(encoded)


# --- 実行 ---


def run_source(state: RunState) -> dict[str, Any]:
    compatibility = state.compatibility
    return _without_missing_values(
        {
            "record_type": RUN_RECORD,
            "source_id": state.ref.source_id,
            "run_id": state.ref.run_id,
            "status": state.status.value,
            "job_id": state.job_id,
            "attempt": state.attempt,
            "unresumable_reason": state.unresumable_reason,
            "format_version": compatibility.format_version,
            "connector_type": compatibility.connector_type,
            "connector_config_digest": compatibility.connector_config_digest,
            "force_delete": compatibility.force_delete,
            "rewrite_mode": compatibility.rewrite_mode,
            "max_raw_bytes": compatibility.max_raw_bytes,
            "expected_enumerated_count": state.expected_enumerated_count,
            "started_at": format_instant(state.started_at),
            "updated_at": format_instant(state.updated_at),
        }
    )


def parse_run_state(source: Mapping[str, Any]) -> RunState:
    """読めない形式は `KeyError`・`TypeError`・`ValueError`。"""
    reason = source.get("unresumable_reason")
    if reason is not None and not isinstance(reason, str):
        raise TypeError("unresumable_reason")
    return RunState(
        ref=RunRef(
            source_id=_require(source, "source_id", str),
            run_id=_require(source, "run_id", str),
        ),
        job_id=_require(source, "job_id", str),
        attempt=_require(source, "attempt", int),
        status=RunStatus(source["status"]),
        unresumable_reason=reason,
        compatibility=Compatibility(
            format_version=_require(source, "format_version", int),
            connector_type=_require(source, "connector_type", str),
            connector_config_digest=_require(source, "connector_config_digest", str),
            force_delete=_require(source, "force_delete", bool),
            rewrite_mode=_require(source, "rewrite_mode", bool),
            max_raw_bytes=_require(source, "max_raw_bytes", int),
        ),
        started_at=parse_instant(_require(source, "started_at", str)),
        updated_at=parse_instant(_require(source, "updated_at", str)),
        expected_enumerated_count=_require(source, "expected_enumerated_count", int),
    )


def _require[T](source: Mapping[str, Any], name: str, expected_type: type[T]) -> T:
    value = source[name]
    # `bool` は `int` の子クラスなので、`isinstance` ではなく型そのものを比べる。
    if type(value) is not expected_type:
        raise TypeError(name)
    return value


# --- 探索対象 ---


def pending_target_source(ref: RunRef, key: str, seq: int) -> dict[str, Any]:
    return _target_source(
        ref,
        TargetSettlement(
            key=key,
            seq=seq,
            status=TargetStatus.PENDING,
            visited=False,
            failure=None,
            counted=False,
            secret_url_excluded_count=0,
        ),
    )


def settled_target_source(ref: RunRef, settlement: TargetSettlement) -> dict[str, Any]:
    return _target_source(ref, settlement)


def _target_source(ref: RunRef, target: TargetSettlement) -> dict[str, Any]:
    return _without_missing_values(
        {
            "record_type": TARGET_RECORD,
            "source_id": ref.source_id,
            "run_id": ref.run_id,
            "status": target.status.value,
            "seq": target.seq,
            "key": encode_text(target.key),
            "visited": target.visited,
            "failure": target.failure,
            "counted": target.counted,
            "secret_url_excluded_count": target.secret_url_excluded_count,
        }
    )


def settlement_of(source: Mapping[str, Any]) -> TargetSettlement:
    return TargetSettlement(
        key=decode_text(source["key"]),
        seq=source["seq"],
        status=TargetStatus(source["status"]),
        visited=source["visited"],
        failure=source.get("failure"),
        counted=source["counted"],
        secret_url_excluded_count=source["secret_url_excluded_count"],
    )


def pending_target_of(source: Mapping[str, Any]) -> PendingTarget:
    return PendingTarget(key=decode_text(source["key"]), is_retry=source.get("is_retry", False))


def known_target_of(source: Mapping[str, Any]) -> KnownTarget:
    target = settlement_of(source)
    return KnownTarget(status=target.status, visited=target.visited, failure=target.failure)


# --- 文書 ---


def pending_document_source(ref: RunRef, document: NewDocument) -> dict[str, Any]:
    return _without_missing_values(
        {
            "record_type": DOCUMENT_RECORD,
            "source_id": ref.source_id,
            "run_id": ref.run_id,
            "status": DocumentStatus.PENDING.value,
            "seq": document.seq,
            "document_id": document.document_id,
            "external_id": encode_text(document.external_id),
            "locator": encode_text(document.locator),
            "size_hint": document.size_hint,
            "display_name": document.display_name,
        }
    )


def invalid_document_source(ref: RunRef, document: InvalidDocument) -> dict[str, Any]:
    return {
        "record_type": DOCUMENT_RECORD,
        "source_id": ref.source_id,
        "run_id": ref.run_id,
        "status": DocumentStatus.INVALID.value,
        "seq": document.seq,
        "external_id": encode_text(document.external_id),
        "display_name": document.display_external_id,
        "error_message": document.error_message,
    }


def pending_document_of(source: Mapping[str, Any]) -> PendingDocument:
    return PendingDocument(
        document_id=source["document_id"],
        external_id=decode_text(source["external_id"]),
        locator=decode_text(source["locator"]),
        size_hint=source.get("size_hint"),
        display_name=source.get("display_name"),
        seq=source["seq"],
        is_retry=source.get("is_retry", False),
    )


def invalid_document_of(source: Mapping[str, Any]) -> InvalidDocument:
    return InvalidDocument(
        external_id=decode_text(source["external_id"]),
        display_external_id=source["display_name"],
        error_message=source["error_message"],
        seq=source["seq"],
    )


def apply_outcome(source: Mapping[str, Any], outcome: DocumentOutcome) -> dict[str, Any]:
    replaced_names = ("change", "extract_failed", "is_retry")
    applied = {name: value for name, value in source.items() if name not in replaced_names}
    applied["status"] = outcome.status.value
    if outcome.status is DocumentStatus.REGISTERED:
        if outcome.change is not None:
            applied["change"] = outcome.change.value
        applied["extract_failed"] = outcome.extract_failed
    return applied


def reset_to_pending(source: Mapping[str, Any]) -> dict[str, Any]:
    """`skipped` の探索対象・文書を `pending` に戻し、付随する項目を初期値にして、再試行の印を
    付ける。
    """
    if source["record_type"] == TARGET_RECORD:
        target = replace(
            settlement_of(source),
            status=TargetStatus.PENDING,
            visited=False,
            failure=None,
            counted=False,
            secret_url_excluded_count=0,
        )
        reset = _target_source(RunRef(source["source_id"], source["run_id"]), target)
    else:
        outcome = DocumentOutcome(source["document_id"], DocumentStatus.PENDING)
        reset = apply_outcome(source, outcome)
    return {**reset, "is_retry": True}


def _without_missing_values(source: Mapping[str, Any]) -> dict[str, Any]:
    return {name: value for name, value in source.items() if value is not None}
