"""LLM に渡す Tool の選別、引数の検査、成否の記録、範囲の強制(CAA 3.2・3.3・3.7)。"""

import json
import logging
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from pydantic_core import from_json

from loreley_chat.mcp_client import McpFailureError, McpSession, ToolDefinition, ToolResult

logger = logging.getLogger(__name__)

SEARCH_DOCUMENTS = "search_documents"
GET_DOCUMENT = "get_document"
LIST_SOURCES = "list_sources"
TOOL_NAMES = (SEARCH_DOCUMENTS, GET_DOCUMENT, LIST_SOURCES)
# 失敗が回復しないと結果の判定に影響する Tool。一覧の失敗は文書の有無を誤らせない。
TRACKED_TOOL_NAMES = (SEARCH_DOCUMENTS, GET_DOCUMENT)
UNKNOWN_TOOL_LABEL = "unknown"

UNKNOWN_TOOL_ERROR = "Unknown tool. Use only the tools that are provided."
INVALID_ARGUMENTS_ERROR = "Invalid arguments: the arguments must be a JSON object."
# 範囲の外として断るときの文。文書やデータソースの情報は入れない。
OUT_OF_SCOPE_SEARCH_ERROR = (
    "The requested source_ids are outside the sources selected by the user, "
    "or are not an array of strings. Omit source_ids to search all selected sources."
)
OUT_OF_SCOPE_DOCUMENT_ERROR = (
    "This document is outside the sources selected by the user, so it cannot be read. "
    "Use search_documents to find documents in the selected sources."
)


class MissingToolError(Exception):
    """`mcp` の Tool の一覧に、使う Tool がない。"""


def to_function_tools(definitions: Sequence[ToolDefinition]) -> list[dict[str, Any]]:
    """定義は `mcp` から得たものをそのまま使う。3 つ以外は渡さない。"""
    by_name = {definition.name: definition for definition in definitions}
    missing = [name for name in TOOL_NAMES if name not in by_name]
    if missing:
        raise MissingToolError(f"missing tools: {', '.join(missing)}")
    return [
        {
            "type": "function",
            "name": name,
            "description": by_name[name].description,
            "parameters": by_name[name].input_schema,
            # 省くと、任意の引数が必須に書き換えられうる。
            "strict": False,
        }
        for name in TOOL_NAMES
    ]


@dataclass(frozen=True)
class ParsedCall:
    name: str
    arguments: dict[str, Any] | None  # JSON のオブジェクトでなければ `None`

    @property
    def is_sendable(self) -> bool:
        return self.name in TOOL_NAMES and self.arguments is not None


def parse_call(name: str, raw_arguments: object) -> ParsedCall:
    try:
        # `from_json` は、`mcp` に送れない単独のサロゲートと、深すぎる入れ子を拒否する。
        arguments = (
            from_json(raw_arguments, allow_inf_nan=False)
            if isinstance(raw_arguments, str)
            else None
        )
        # `1e400` のように大きすぎる数は、上の解析を通って無限大になる。
        json.dumps(arguments, allow_nan=False)
    except ValueError:
        arguments = None
    return ParsedCall(name, arguments if isinstance(arguments, dict) else None)


class ToolRunner:
    """1 つの質問の Tool の呼び出しと、その結果の記録。"""

    def __init__(self, session: McpSession, source_ids: frozenset[str] | None) -> None:
        self._session = session
        # 検索・取得してよいデータソース。絞り込みなしの `None` と空集合を取り違えると
        # 全件検索になるので、真偽ではなく `is None` で判定する。
        self._source_ids = source_ids
        # (Tool 名, 引数) ごとの最後の成否。同じ呼び出しが後で成功したときだけ回復とみなす。
        self._succeeded_by_call: dict[tuple[str, str], bool] = {}
        self._has_unrecoverable_failure = False
        self._queries: dict[str, None] = {}
        self.has_successful_search = False
        self.has_found_documents = False
        self.num_calls: Counter[str] = Counter()
        self.num_failures: Counter[str] = Counter()

    @property
    def queries(self) -> list[str]:
        """成功した検索の語。実行した順で、重複と空の検索語を除く。"""
        return list(self._queries)

    @property
    def has_unresolved_failure(self) -> bool:
        return self._has_unrecoverable_failure or not all(self._succeeded_by_call.values())

    async def run(self, call: ParsedCall) -> ToolResult:
        """`mcp` に送れない呼び出しと、範囲の外の呼び出しは、固定のエラー文を返す。"""
        label = call.name if call.name in TOOL_NAMES else UNKNOWN_TOOL_LABEL
        self.num_calls[label] += 1
        if not call.is_sendable:
            self.num_failures[label] += 1
            # 比べる引数がないので、後の呼び出しが成功しても回復しない。
            if call.name in TRACKED_TOOL_NAMES:
                self._has_unrecoverable_failure = True
            is_known = call.name in TOOL_NAMES
            return ToolResult(
                error_message=INVALID_ARGUMENTS_ERROR if is_known else UNKNOWN_TOOL_ERROR
            )

        arguments = call.arguments
        if self._source_ids is not None and call.name == SEARCH_DOCUMENTS:
            arguments = _narrow_search_arguments(arguments, self._source_ids)
            if arguments is None:
                return self._refuse(label, OUT_OF_SCOPE_SEARCH_ERROR)

        result = await self._session.call_tool(call.name, arguments)
        is_success = result.content is not None
        if call.name in TRACKED_TOOL_NAMES:
            # LLM の書き方ではなく実際に送った引数で比べ、同じ呼び出しの回復を見落とさない。
            canonical = json.dumps(arguments, sort_keys=True, ensure_ascii=False)
            self._succeeded_by_call[call.name, canonical] = is_success
        if not is_success:
            self.num_failures[label] += 1
            return result

        content = result.content
        if self._source_ids is not None:
            content = _restrict_content(call.name, content, self._source_ids)
            if content is None:
                return self._refuse(label, OUT_OF_SCOPE_DOCUMENT_ERROR)
        self._record_success(call, content)
        return ToolResult(content=content)

    def _refuse(self, label: str, error_message: str) -> ToolResult:
        """範囲の外という確定した結果。検索や取得の失敗としては扱わない(CAA 3.3)。"""
        self.num_failures[label] += 1
        return ToolResult(error_message=error_message)

    def _record_success(self, call: ParsedCall, content: dict[str, Any]) -> None:
        if call.name == GET_DOCUMENT:
            self.has_found_documents = True
        if call.name != SEARCH_DOCUMENTS:
            return
        self.has_successful_search = True
        # 末尾より後ろの `offset` では `items` が空でも、文書はある。
        if content.get("items") or content.get("total"):
            self.has_found_documents = True
        query = call.arguments.get("query")
        if isinstance(query, str) and query.strip():
            self._queries[query] = None


def _narrow_search_arguments(
    arguments: dict[str, Any], source_ids: frozenset[str]
) -> dict[str, Any] | None:
    """LLM の `source_ids` を範囲の中に置き換える。`None` は、`mcp` に送らずに断る。"""
    requested = arguments.get("source_ids")
    if requested is None or requested == []:
        narrowed = source_ids
    # JSON の配列を書いた文字列も通さない。MCP の SDK が配列に読み替えるため。
    elif isinstance(requested, list) and all(isinstance(item, str) for item in requested):
        narrowed = source_ids.intersection(requested)
    else:
        return None
    # `mcp` は空の `source_ids` を指定なし(全件)として扱う。
    if not narrowed:
        return None
    return arguments | {"source_ids": sorted(narrowed)}


def _restrict_content(
    name: str, content: dict[str, Any], source_ids: frozenset[str]
) -> dict[str, Any] | None:
    """成功した結果を、LLM に渡してよい内容にする。`None` は、文書ごと断る。"""
    if name == GET_DOCUMENT:
        return content if _is_in_scope(content, source_ids) else None

    items = content.get("items")
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise McpFailureError("the tool result has no item list")
    items_in_scope = [item for item in items if _is_in_scope(item, source_ids)]
    if name == LIST_SOURCES:
        # `total` は範囲の外を含む件数なので除く。`next_offset` は続きを読むのに要る。
        kept = {key: value for key, value in content.items() if key != "total"}
        return kept | {"items": items_in_scope}
    # 送った絞り込みが効いていないので、`total` なども信用できない。
    if len(items_in_scope) != len(items):
        raise McpFailureError("the search result has a document outside the selected sources")
    return content


def _is_in_scope(item: dict[str, Any], source_ids: frozenset[str]) -> bool:
    source_id = item.get("source_id")
    return isinstance(source_id, str) and source_id in source_ids
