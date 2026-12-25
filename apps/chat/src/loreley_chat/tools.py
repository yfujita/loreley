"""LLM に渡す Tool の選別、引数の検査、呼び出しごとの成否の記録(CAA 3.2・3.3)。"""

import json
import logging
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from pydantic_core import from_json

from loreley_chat.mcp_client import McpSession, ToolDefinition, ToolResult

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

    def __init__(self, session: McpSession) -> None:
        self._session = session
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
        """`mcp` に送れない呼び出しは、固定のエラー文を返す。"""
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

        result = await self._session.call_tool(call.name, call.arguments)
        is_success = result.content is not None
        if call.name in TRACKED_TOOL_NAMES:
            canonical = json.dumps(call.arguments, sort_keys=True, ensure_ascii=False)
            self._succeeded_by_call[call.name, canonical] = is_success
        if is_success:
            self._record_success(call, result.content)
        else:
            self.num_failures[label] += 1
        return result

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
