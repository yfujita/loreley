"""回答生成の繰り返し(CAA 3.1)と、途中の文の扱い(CAA 3.6)。"""

import json
import logging
import time
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager, aclosing
from typing import Any

from loreley_chat import prompt, tools
from loreley_chat.citations import CitationRegistry
from loreley_chat.contract import (
    AnswerRequest,
    ChatEvent,
    DeltaEvent,
    DoneEvent,
    ErrorCode,
    Outcome,
    Phase,
    StatusEvent,
    error_event,
)
from loreley_chat.llm import (
    CommentaryItem,
    LlmClient,
    LlmError,
    LlmFailureKind,
    ResponseCompleted,
    TextDelta,
)
from loreley_chat.mcp_client import McpFailureError, McpSession, ToolResult
from loreley_chat.outcome import decide_outcome

logger = logging.getLogger(__name__)

Emit = Callable[[ChatEvent], Awaitable[None]]
OpenMcpSession = Callable[[], AbstractAsyncContextManager[McpSession]]


class _AnswerError(Exception):
    def __init__(self, code: ErrorCode) -> None:
        super().__init__(code)
        self.code = code


class _ResponseText:
    """1 回の応答の文。回答に含めない途中の説明を除いて保持し、必要なら配信する。"""

    def __init__(self, emit: Emit, *, is_live: bool) -> None:
        self._emit = emit
        self._is_live = is_live
        self._commentary: set[int | None] = set()
        self._deltas: list[TextDelta] = []

    @property
    def text(self) -> str:
        return "".join(delta.text for delta in self._deltas)

    async def add(self, delta: TextDelta) -> None:
        if delta.output_index in self._commentary or not delta.text:
            return
        self._deltas.append(delta)
        if self._is_live:
            await self._emit(DeltaEvent(text=delta.text))

    async def exclude(self, item: CommentaryItem) -> None:
        self._commentary.add(item.output_index)
        kept = [delta for delta in self._deltas if delta.output_index not in self._commentary]
        if len(kept) == len(self._deltas):
            return
        self._deltas = kept
        if not self._is_live:
            return
        # 送り終えた文は、`status` で取り消してから、残りを送り直す。
        await self._emit(StatusEvent(phase=Phase.THINKING))
        if kept:
            await self._emit(DeltaEvent(text=self.text))


class _Conversation:
    """1 つの質問の処理と、その間だけ持つ状態。"""

    def __init__(
        self, request: AnswerRequest, llm: LlmClient, max_llm_calls: int, emit: Emit
    ) -> None:
        self._llm = llm
        self._max_llm_calls = max_llm_calls
        self._emit = emit
        self._input = prompt.build_initial_input(request)
        # `None` は絞り込みなし。範囲は質問ごとにここで 1 回だけ作る(CAA 3.1)。
        self._source_ids = None if request.source_ids is None else frozenset(request.source_ids)
        self._citations = CitationRegistry()
        self.num_llm_calls = 0
        self.runner: tools.ToolRunner | None = None

    async def run(self, session: McpSession) -> tuple[str | None, DoneEvent]:
        """最後にまとめて送る文(なければ `None`)と、終端のイベントを返す。"""
        function_tools = tools.to_function_tools(await session.list_tools())
        self.runner = tools.ToolRunner(session, self._source_ids)
        while True:
            self.num_llm_calls += 1
            is_last_call = self.num_llm_calls == self._max_llm_calls
            # 文書が見つかるまでは、根拠のない文を見せてから消すことを避けるために送らない。
            is_live = self.runner.has_found_documents
            text, items = await self._call_llm(function_tools, is_last_call, is_live)
            calls = [item for item in items if item.get("type") == "function_call"]
            if not calls:
                return self._conclude(text, is_live=is_live, is_limit_reached=is_last_call)
            if is_last_call:
                raise _AnswerError(ErrorCode.LLM_CALL_LIMIT)
            self._input += items
            for call in calls:
                self._input.append(await self._run_tool(call))

    async def _call_llm(
        self, function_tools: list[dict[str, Any]], is_last_call: bool, is_live: bool
    ) -> tuple[str, list[dict[str, Any]]]:
        await self._emit(StatusEvent(phase=Phase.THINKING))
        response_text = _ResponseText(self._emit, is_live=is_live)
        input_items = [*self._input, prompt.final_call_message()] if is_last_call else self._input
        events = self._llm.stream_response(
            instructions=prompt.INSTRUCTIONS,
            input_items=input_items,
            tools=function_tools,
            is_tool_call_allowed=not is_last_call,
        )
        items: list[dict[str, Any]] = []
        # 送信を待つ間に取り消されても LLM への接続を閉じるように、明示的に閉じる。
        async with aclosing(events):
            async for event in events:
                match event:
                    case TextDelta():
                        await response_text.add(event)
                    case CommentaryItem():
                        await response_text.exclude(event)
                    case ResponseCompleted():
                        items = event.items
        return response_text.text, items

    async def _run_tool(self, item: dict[str, Any]) -> dict[str, Any]:
        call = tools.parse_call(item["name"], item.get("arguments"))
        if call.is_sendable:
            phase = Phase.READING if call.name == tools.GET_DOCUMENT else Phase.SEARCHING
            await self._emit(StatusEvent(phase=phase))
        result = await self.runner.run(call)
        output = self._tool_output(call.name, result)
        return {"type": "function_call_output", "call_id": item["call_id"], "output": output}

    def _tool_output(self, name: str, result: ToolResult) -> str:
        if result.content is None:
            return result.error_message or ""
        content = result.content
        if name == tools.GET_DOCUMENT:
            marker = self._citations.register(content)
            if marker is not None:
                content = {**content, "citation": marker}
        return json.dumps(content, ensure_ascii=False)

    def _conclude(
        self, text: str, *, is_live: bool, is_limit_reached: bool
    ) -> tuple[str | None, DoneEvent]:
        if not text.strip():
            raise LlmError(LlmFailureKind.INVALID_RESPONSE, "the response has no text")
        citations = self._citations.cited_in(text)
        outcome = decide_outcome(
            has_citations=bool(citations),
            has_unresolved_failure=self.runner.has_unresolved_failure,
            has_successful_search=self.runner.has_successful_search,
            has_found_documents=self.runner.has_found_documents,
        )
        if outcome is None:
            raise _AnswerError(ErrorCode.SEARCH_FAILED)
        done = DoneEvent(
            outcome=outcome,
            incomplete=is_limit_reached or self.runner.has_unresolved_failure,
            queries=self.runner.queries,
            citations=citations,
        )
        is_held_back = not is_live and outcome is not Outcome.NOT_FOUND
        return (text if is_held_back else None), done


async def answer_question(
    request: AnswerRequest,
    *,
    llm: LlmClient,
    open_session: OpenMcpSession,
    max_llm_calls: int,
    emit: Emit,
) -> None:
    """取り消されない限り、終端のイベント(`done` か `error`)を必ず 1 つ送る。"""
    started_at = time.monotonic()
    conversation = _Conversation(request, llm, max_llm_calls, emit)
    result = "cancelled"
    try:
        try:
            async with open_session() as session:
                held_text, done = await conversation.run(session)
        except _AnswerError as error:
            code = error.code
        except LlmError as error:
            code = ErrorCode(error.kind)
            # コンテキストの超過は業務エラーで、会話の内容を含みうる詳細は出さない。
            if error.kind is not LlmFailureKind.CONTEXT_TOO_LONG:
                logger.error("llm call failed: %s %s", code, error.detail, exc_info=error)
        except (McpFailureError, tools.MissingToolError) as error:
            code = ErrorCode.SEARCH_FAILED
            logger.error("mcp failed: %s", error, exc_info=error)
        except Exception:
            code = ErrorCode.INTERNAL_ERROR
            logger.exception("unexpected error while answering")
        else:
            if held_text is not None:
                await emit(DeltaEvent(text=held_text))
            await emit(done)
            result = f"{done.outcome} incomplete={str(done.incomplete).lower()}"
            return
        await emit(error_event(code))
        result = f"error={code}"
    finally:
        runner = conversation.runner
        logger.info(
            "answer result=%s elapsed_ms=%.1f llm_calls=%d tool_calls=%s tool_failures=%s",
            result,
            (time.monotonic() - started_at) * 1000,
            conversation.num_llm_calls,
            dict(runner.num_calls) if runner else {},
            dict(runner.num_failures) if runner else {},
        )
