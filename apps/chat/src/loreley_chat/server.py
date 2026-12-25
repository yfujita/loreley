"""FastAPI アプリ: CEP-01・CEP-02・/healthz、要求の検査、逐次配信と取り消し(CA 3〜5 章)。"""

from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Annotated

import anyio
from anyio.streams.memory import MemoryObjectReceiveStream, MemoryObjectSendStream
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import ValidationError
from starlette.exceptions import HTTPException

from loreley_chat import request_guard
from loreley_chat.answer import OpenMcpSession, answer_question
from loreley_chat.config import ChatConfig, LlmSettings
from loreley_chat.contract import (
    AnswerRequest,
    ChatEvent,
    RequestRefusal,
    RequestRefusedError,
    StatusResponse,
    refusal_response_parts,
)
from loreley_chat.llm import LlmClient, LlmConnection, create_llm_client
from loreley_chat.mcp_client import open_mcp_session

ANSWERS_PATH = "/api/chat/v1/answers"
STATUS_PATH = "/api/chat/v1/status"
HEALTH_PATH = "/healthz"
# 配信が詰まると生成側も待つようにして、イベントが無制限にたまるのを防ぐ。
EVENT_BUFFER_SIZE = 8
NO_STORE = {"Cache-Control": "no-store"}

LlmOpener = Callable[[LlmConnection], AbstractAsyncContextManager[LlmClient]]


def describe_status(llm: LlmSettings | None) -> StatusResponse:
    """CEP-02 の応答。CEP-01 の送り先の照合にも使い、作り方がずれないようにする。"""
    if llm is None:
        return StatusResponse(enabled=False, llm_host=None, llm_model=None)
    return StatusResponse(enabled=True, llm_host=llm.host, llm_model=llm.model)


async def _accept_answer_request(request: Request, llm: LlmSettings | None) -> AnswerRequest:
    """順に、Host・Origin、有効か、要求の形、送り先を調べる(CA 3.1)。"""
    request_guard.require_loopback_host(request.headers)
    request_guard.require_same_origin(request.headers)
    if llm is None:
        raise RequestRefusedError(RequestRefusal.CHAT_DISABLED)

    media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if media_type != "application/json":
        raise RequestRefusedError(RequestRefusal.INVALID_REQUEST)
    try:
        answer_request = AnswerRequest.model_validate_json(await request.body())
    except ValidationError:
        raise RequestRefusedError(RequestRefusal.INVALID_REQUEST) from None

    status = describe_status(llm)
    displayed = (answer_request.llm_host, answer_request.llm_model)
    if displayed != (status.llm_host, status.llm_model):
        raise RequestRefusedError(RequestRefusal.LLM_DESTINATION_CHANGED)
    return answer_request


def create_app(
    config: ChatConfig,
    *,
    open_llm: LlmOpener = create_llm_client,
    open_session: OpenMcpSession | None = None,
) -> FastAPI:
    """`open_llm` と `open_session` は、テストの差し替え用。"""
    open_session = open_session or (lambda: open_mcp_session(config.mcp_url))
    llm_client: LlmClient | None = None

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        nonlocal llm_client
        # 無効なら LLM のクライアントを作らず、通信の経路を持たない。
        if config.llm is None:
            yield
            return
        connection = LlmConnection(
            base_url=config.llm.base_url,
            api_key=config.llm.api_key,
            model=config.llm.model,
            reasoning_effort=config.llm.reasoning_effort,
        )
        async with open_llm(connection) as client:
            llm_client = client
            yield

    async def run_answer(
        answer_request: AnswerRequest, send: MemoryObjectSendStream[ChatEvent]
    ) -> None:
        async with send:
            await answer_question(
                answer_request,
                llm=llm_client,
                open_session=open_session,
                max_llm_calls=config.llm.max_calls,
                emit=send.send,
            )

    async def answer_events(request: Request) -> AsyncIterator[MemoryObjectReceiveStream]:
        # 応答を始める前に検査し、失敗を HTTP ステータスで返せるようにする。
        answer_request = await _accept_answer_request(request, config.llm)
        send, receive = anyio.create_memory_object_stream[ChatEvent](EVENT_BUFFER_SIZE)
        # 処理は別のタスクで動かし、切断・停止ではここで取り消す。応答のジェネレータの中に
        # 上流の接続を置くと、取り消しの後始末が遅れる経路があるため。
        async with receive, anyio.create_task_group() as tasks:
            tasks.start_soon(run_answer, answer_request, send)
            yield receive
            tasks.cancel_scope.cancel()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.router.redirect_slashes = False

    @app.exception_handler(RequestRefusedError)
    async def refused(_: Request, error: RequestRefusedError) -> JSONResponse:
        status, body = refusal_response_parts(error.code)
        return JSONResponse(body, status_code=status, headers=NO_STORE)

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, error: HTTPException) -> JSONResponse:
        codes = {404: RequestRefusal.NOT_FOUND, 405: RequestRefusal.METHOD_NOT_ALLOWED}
        _, body = refusal_response_parts(codes.get(error.status_code, RequestRefusal.HTTP_ERROR))
        headers = NO_STORE | dict(error.headers or {})
        return JSONResponse(body, status_code=error.status_code, headers=headers)

    # 登録しないと、FastAPI は本文が JSON でない 500 を返す。例外はこの後も送出され、
    # 外側の `AccessLogMiddleware` が記録する。
    @app.exception_handler(Exception)
    async def unexpected_error(_: Request, __: Exception) -> JSONResponse:
        status, body = refusal_response_parts(RequestRefusal.INTERNAL_ERROR)
        return JSONResponse(body, status_code=status, headers=NO_STORE)

    @app.post(ANSWERS_PATH, response_class=EventSourceResponse)
    async def answers(
        events: Annotated[MemoryObjectReceiveStream, Depends(answer_events)],
    ) -> AsyncIterator[ServerSentEvent]:
        async for event in events:
            yield ServerSentEvent(event=event.event_name, data=event)

    @app.get(STATUS_PATH)
    async def status(request: Request) -> JSONResponse:
        request_guard.require_loopback_host(request.headers)
        return JSONResponse(describe_status(config.llm).model_dump(), headers=NO_STORE)

    @app.get(HEALTH_PATH)
    async def healthz() -> PlainTextResponse:
        """何にも接続しない死活確認。"""
        return PlainTextResponse("ok")

    return app
