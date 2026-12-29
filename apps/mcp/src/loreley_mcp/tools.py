"""3 つの Tool の処理: 制限の確認 → Search API の呼び出し → 応答の組み立て(M 2〜5 章)。

失敗はここで `ToolError`(固定のエラー文)に変え、呼び出しごとのログと失敗の記録も行う
(MA 7.1)。通常の呼び出しログには、引数の値を含めない。
"""

import logging
import time
from collections.abc import Awaitable, Callable, Collection, Mapping
from dataclasses import dataclass
from typing import Annotated, Any

import anyio
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError
from pydantic import BaseModel, Field, ValidationError

from loreley_mcp import errors, results
from loreley_mcp.bearer import bearer_token
from loreley_mcp.errors import Category, ToolFailure, ToolName
from loreley_mcp.limits import CallLimits
from loreley_mcp.search_api import DocumentContent, SearchApiClient, SearchApiError

logger = logging.getLogger(__name__)

# 順番待ちを含む。クライアントが待つ 60 秒より先に、意味の分かるエラーを返す(MA 4.2)。
TOOL_DEADLINE_SECONDS = 40.0
MAX_SEARCH_LIMIT = 20
MAX_CONTENT_LENGTH = 10_000
# 省略時の `limit`(Search API の既定)。10,000 件の境界で下げる値を決めるためだけに使う。
DEFAULT_SEARCH_LIMIT = 10
OUTCOME_OK = "ok"


@dataclass(frozen=True)
class ToolDependencies:
    """lifespan で作り、全呼び出しで共有する。"""

    search_api: SearchApiClient
    limits: CallLimits


ToolContext = Context[ToolDependencies, Any]


async def search_documents(
    ctx: ToolContext,
    query: str,
    source_ids: list[str] | None = None,
    limit: Annotated[int, Field(le=MAX_SEARCH_LIMIT)] | None = None,
    offset: int | None = None,
) -> results.SearchDocumentsResult:
    dependencies = ctx.request_context.lifespan_context
    return await _run(
        ToolName.SEARCH_DOCUMENTS,
        ctx,
        fetch=lambda token: dependencies.search_api.search_documents(
            token,
            query=query,
            source_ids=source_ids,
            limit=_limit_within_window(limit, offset),
            offset=offset,
        ),
        build=results.build_search_result,
    )


async def get_document(
    ctx: ToolContext,
    # パスに入る唯一の値(MA 5.2)。
    document_id: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")],
    offset: int | None = None,
    max_length: Annotated[int, Field(le=MAX_CONTENT_LENGTH)] | None = None,
) -> DocumentContent:
    dependencies = ctx.request_context.lifespan_context
    return await _run(
        ToolName.GET_DOCUMENT,
        ctx,
        fetch=lambda token: dependencies.search_api.fetch_document(
            token, document_id, offset=offset, max_length=max_length
        ),
        build=results.build_document_result,
    )


async def list_sources(
    ctx: ToolContext, offset: Annotated[int, Field(ge=0)] = 0
) -> results.ListSourcesResult:
    dependencies = ctx.request_context.lifespan_context
    return await _run(
        ToolName.LIST_SOURCES,
        ctx,
        fetch=dependencies.search_api.list_sources,
        build=lambda sources: results.build_list_sources_result(sources, offset=offset),
    )


async def call_checked[ResultT](
    name: str,
    accepted_arguments: Collection[str],
    arguments: Mapping[str, object],
    call: Callable[[], Awaitable[ResultT]],
) -> ResultT:
    """Tool の関数に届く前の拒否(未知の引数と、SDK の引数の検証)も呼び出しログに残す。"""
    tool = ToolName(name)
    started_at = time.monotonic()
    # SDK は未知の引数を黙って捨てるので、存在しない絞り込みが効いたと誤解される(M 2.1)。
    if arguments.keys() - set(accepted_arguments):
        raise _rejected(tool, errors.UNKNOWN_ARGUMENT, started_at)
    try:
        return await call()
    except ToolError as error:
        # `UnexpectedToolError`(戻り値の変換の失敗など)も原因が `ValidationError` になりうるが、
        # 引数の誤りではない。原因は SDK が記録する。
        is_unexpected = isinstance(error, UnexpectedToolError)
        if not is_unexpected and isinstance(error.__cause__, ValidationError):
            _log_call(tool, Category.INVALID_REQUEST, started_at, len(str(error)))
        raise


def _limit_within_window(limit: int | None, offset: int | None) -> int | None:
    """`offset + limit` が検索結果をたどれる上限を超えないように、末尾でだけ `limit` を下げる。"""
    last_full_page_offset = results.MAX_RESULT_WINDOW - MAX_SEARCH_LIMIT
    if offset is None or not last_full_page_offset < offset < results.MAX_RESULT_WINDOW:
        return limit
    requested = DEFAULT_SEARCH_LIMIT if limit is None else limit
    return min(requested, results.MAX_RESULT_WINDOW - offset)


async def _run[ResponseT, ResultT: BaseModel](
    tool: ToolName,
    ctx: ToolContext,
    *,
    fetch: Callable[[str], Awaitable[ResponseT]],
    build: Callable[[ResponseT], ResultT],
) -> ResultT:
    started_at = time.monotonic()
    # 共有の状態に置かず、呼び出しのたびに要求のヘッダーから取る(利用者の混線を防ぐ)。
    token = bearer_token(ctx.headers)
    if token is None:
        raise _rejected(tool, errors.UNAUTHENTICATED, started_at)
    limits = ctx.request_context.lifespan_context.limits
    if not limits.try_count_call(token):
        raise _rejected(tool, errors.RATE_LIMITED, started_at)
    try:
        with anyio.fail_after(TOOL_DEADLINE_SECONDS):
            async with limits.concurrency_slot:
                response = await fetch(token)
        result = build(response)
    except Exception as error:
        failure = _failure_of(error, tool)
        if not failure.is_business_error:
            status = error.status if isinstance(error, SearchApiError) else None
            logger.error("tool=%s failed status=%s", tool, status, exc_info=error)
        raise _rejected(tool, failure, started_at) from error

    _log_call(tool, OUTCOME_OK, started_at, len(results.to_compact_json(result)))
    return result


def _failure_of(error: Exception, tool: ToolName) -> ToolFailure:
    match error:
        case SearchApiError():
            return errors.from_search_api_error(error, tool)
        case results.DocumentTooLargeError(fits_with_shorter_content=True):
            return errors.DOCUMENT_TOO_LARGE
        case results.DocumentTooLargeError():
            return errors.DOCUMENT_METADATA_TOO_LARGE
        case results.ItemTooLargeError():
            return errors.item_too_large(error.offset)
        case TimeoutError():
            return errors.unavailable(tool)
        case _:
            return errors.UNEXPECTED


def _rejected(tool: ToolName, failure: ToolFailure, started_at: float) -> ToolError:
    _log_call(tool, failure.category, started_at, len(failure.message))
    return ToolError(failure.message)


def _log_call(tool: ToolName, outcome: str, started_at: float, num_chars: int) -> None:
    elapsed_ms = (time.monotonic() - started_at) * 1000
    logger.info("tool=%s result=%s elapsed_ms=%.1f chars=%d", tool, outcome, elapsed_ms, num_chars)
