"""列挙で Connector が返す値の確認(module 4.7。interface 3.3・5.3。architecture 4.6・7.7)。

状態を持たない 2 つの関数だけを置く。重複・衝突・文書数の上限の判定は、保存した文書の記録と
比べるので、`crawl`(探索のループ)が行う。
"""

from dataclasses import dataclass

from loreley_crawler.common.display_text import format_display_text
from loreley_crawler.connectors.interface import (
    ConnectorError,
    DocumentRef,
    EnumerationSkip,
    EnumerationSkipReason,
    FoundTarget,
    TargetExplored,
    VisitedTarget,
)
from loreley_crawler.documents.document_id import compute_document_id
from loreley_crawler.documents.identifiers import apply_external_id_rules
from loreley_crawler.documents.settings import DocumentsSettings


@dataclass(frozen=True)
class EnumeratedDocument:
    """規則適用後の文書参照。`ref` は `fetch` にそのまま渡す。"""

    document_id: str
    external_id: str  # Indexer に送る最終形
    ref: DocumentRef
    # 前にスキップして、再開で処理し直している(失敗しても連続スキップに数えない)。
    is_retry: bool = False


@dataclass(frozen=True)
class InvalidExternalId:
    """`invalid_external_id` の文書。`document_id` を算出できず、登録も `last-seen` もできない。

    `display_external_id` は、規則適用前の値の表示用の文字列(孤立サロゲートの置換、制御文字の
    エスケープ、切り詰めを適用済み)。`warnings` の例に使う(architecture CA-P-25)。
    """

    error: ConnectorError
    display_external_id: str


def admit_document(
    ref: DocumentRef, *, source_id: str, settings: DocumentsSettings
) -> EnumeratedDocument | InvalidExternalId:
    """`external_id` の規則を適用して、`document_id` を付ける。"""
    try:
        external_id = apply_external_id_rules(ref.external_id)
    except ConnectorError as error:
        display = format_display_text(ref.external_id, max_chars=settings.display_max_chars)
        return InvalidExternalId(error, display)
    return EnumeratedDocument(compute_document_id(source_id, external_id), external_id, ref)


def check_exploration_item(item: object) -> None:
    """`explore` が返した値が契約の形かを確かめる。

    形が違うものを、完了や文書と取り違えない。保存できない値を状態に書かない。違反は呼び出し側で
    `connector_internal_error` になる。
    """
    match item:
        case DocumentRef():
            _check_document_ref(item)
        case EnumerationSkip():
            _check_enumeration_skip(item)
        case FoundTarget():
            _check_non_empty_text(item.key, "key of a FoundTarget")
        case TargetExplored():
            _check_target_explored(item)
        case _:
            raise TypeError(
                "explore must return FoundTarget, DocumentRef, EnumerationSkip or TargetExplored"
            )


def _check_document_ref(ref: DocumentRef) -> None:
    if not isinstance(ref.external_id, str):
        raise TypeError("external_id of a DocumentRef must be a string")
    _check_non_empty_text(ref.locator, "locator of a DocumentRef")
    # `bool` は `int` の子クラスだが、大きさとして受け付けない。
    if ref.size_hint is not None and type(ref.size_hint) is not int:
        raise TypeError("size_hint of a DocumentRef must be an int or None")
    if ref.display_name is not None and not isinstance(ref.display_name, str):
        raise TypeError("display_name of a DocumentRef must be a string or None")


def _check_enumeration_skip(skip: EnumerationSkip) -> None:
    if not isinstance(skip.reason, EnumerationSkipReason):
        raise TypeError("reason of an EnumerationSkip must be an EnumerationSkipReason")
    if not isinstance(skip.message, str) or not isinstance(skip.display_name, str):
        raise TypeError("message and display_name of an EnumerationSkip must be strings")
    if type(skip.is_retry) is not bool:
        raise TypeError("is_retry of an EnumerationSkip must be a bool")
    minimum_count = 0 if skip.is_retry else 1
    if type(skip.consecutive_count) is not int or skip.consecutive_count < minimum_count:
        raise TypeError("consecutive_count of an EnumerationSkip must be a positive int")


def _check_target_explored(explored: TargetExplored) -> None:
    if not isinstance(explored.visited, tuple):
        raise TypeError("visited of a TargetExplored must be a tuple")
    for visited in explored.visited:
        if not isinstance(visited, VisitedTarget):
            raise TypeError("visited of a TargetExplored must contain VisitedTarget")
        _check_non_empty_text(visited.key, "key of a VisitedTarget")
        failure = visited.failure
        if failure is not None and not (isinstance(failure, str) and failure.isascii()):
            raise TypeError("failure of a VisitedTarget must be an ASCII string or None")
    if type(explored.counted) is not bool:
        raise TypeError("counted of a TargetExplored must be a bool")
    count = explored.secret_url_excluded_count
    if type(count) is not int or count < 0:
        raise TypeError("secret_url_excluded_count of a TargetExplored must be a non-negative int")


def _check_non_empty_text(value: object, name: str) -> None:
    if not isinstance(value, str) or not value:
        raise TypeError(f"{name} must be a non-empty string")
