"""Bulk の `create` と版条件つき `index`(状態ストアだけが使う。module 3章。crawl-state の 3.4)。

Bulk は一部が失敗しても HTTP 200 を返すので、項目を全件調べる。
- 409(作成済み・版の競合)は、呼び出し側が読み直して判断するので、ID の集合で返す。
- 429・5xx・索引全体の異常が 1 件でもあれば `StoreUnavailableError("bulk_incomplete")`。
- それ以外のエラーは `StoreUnexpectedResponseError`。
例外のときも、ほかの項目は書かれていることがある。
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from opensearchpy import OpenSearch

from loreley_crawler.common.errors import StoreUnavailableError, StoreUnexpectedResponseError
from loreley_crawler.infrastructure.opensearch.classification import (
    HTTP_TOO_MANY_REQUESTS,
    UNAVAILABLE_ERROR_TYPES,
    extract_error_type,
)
from loreley_crawler.infrastructure.opensearch.client_calls import run_query

HTTP_CONFLICT = 409


@dataclass(frozen=True)
class CreateAction:
    """記録が存在しない場合だけ作る。"""

    record_id: str
    source: Mapping[str, Any]


@dataclass(frozen=True)
class ReplaceAction:
    """読んだ版のときだけ置き換える。"""

    record_id: str
    source: Mapping[str, Any]
    seq_no: int
    primary_term: int


WriteAction = CreateAction | ReplaceAction


def write_in_bulk(client: OpenSearch, index_name: str, actions: Sequence[WriteAction]) -> set[str]:
    """`actions` を 1 回の `_bulk` で送り、409 になった ID を返す。

    件数の分割は呼び出し側が行う。同じ ID を 2 つ含めないこと。
    """
    if not actions:
        return set()
    body = [line for action in actions for line in _action_lines(index_name, action)]
    response = run_query(lambda: client.bulk(body=body))
    return _conflicted_ids(response, actions)


def _action_lines(index_name: str, action: WriteAction) -> list[Mapping[str, Any]]:
    target = {"_index": index_name, "_id": action.record_id}
    if isinstance(action, CreateAction):
        return [{"create": target}, action.source]
    return [
        {"index": {**target, "if_seq_no": action.seq_no, "if_primary_term": action.primary_term}},
        action.source,
    ]


def _conflicted_ids(response: Mapping[str, Any], actions: Sequence[WriteAction]) -> set[str]:
    items = response["items"]
    if len(items) != len(actions):
        raise StoreUnexpectedResponseError("bulk_item_count")
    conflicted: set[str] = set()
    is_incomplete = False
    unexpected_error_type: str | None = None
    # 応答の項目は、要請と同じ順に並ぶ。
    for action, item in zip(actions, items, strict=True):
        (result,) = item.values()
        status = result["status"]
        if 200 <= status < 300:
            continue
        if status == HTTP_CONFLICT:
            conflicted.add(action.record_id)
            continue
        error_type = extract_error_type({"error": result.get("error")})
        if (
            status == HTTP_TOO_MANY_REQUESTS
            or status >= 500
            or error_type in UNAVAILABLE_ERROR_TYPES
        ):
            is_incomplete = True
        else:
            unexpected_error_type = error_type or f"http_{status}"
    if is_incomplete:
        raise StoreUnavailableError("bulk_incomplete")
    if unexpected_error_type is not None:
        raise StoreUnexpectedResponseError(unexpected_error_type)
    return conflicted
