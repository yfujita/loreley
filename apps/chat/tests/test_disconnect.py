"""ブラウザの切断で、どの段階でも処理を取り消す(CA 5 章、CHAT-V-2)。

依存の更新で切断が伝わらなくなると、LLM の呼び出しと課金が続くので、実際の uvicorn で確かめる。
"""

import asyncio
import json
import logging
import socket
import time
from functools import partial
from typing import Any

import anyio
import httpx2
import pytest

from loreley_chat.answer import answer_question
from loreley_chat.contract import AnswerRequest, ChatEvent
from loreley_chat.llm import create_llm_client
from loreley_chat.server import create_app
from tests.support import (
    AUTHORIZATION,
    FakeAuthApi,
    FakeMcp,
    answer_body,
    chat_config,
    connection,
    delta,
    llm_settings,
    running_server,
    search,
    sse_response,
    wait_until,
)


class Recorder:
    def __init__(self) -> None:
        self.reached = False
        self.cancelled = False

    async def block(self) -> None:
        self.reached = True
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            self.cancelled = True
            raise


class EndlessDeltas(httpx2.AsyncByteStream):
    def __init__(self, recorder: Recorder) -> None:
        self._recorder = recorder

    async def __aiter__(self):
        try:
            while True:
                yield delta("x")
                self._recorder.reached = True
                await asyncio.sleep(0.005)
        finally:
            self._recorder.cancelled = True


CANCELLED_LOG_LINE = "answer result=cancelled"


def app_blocking_at(stage: str, recorder: Recorder):
    async def handle(request: httpx2.Request) -> httpx2.Response:
        headers = {"content-type": "text/event-stream"}
        if stage == "llm":
            await recorder.block()
        if stage == "streaming":
            return httpx2.Response(200, headers=headers, stream=EndlessDeltas(recorder))
        return httpx2.Response(200, headers=headers, content=search("a"))

    class BlockingTool(FakeMcp):
        def server(self):
            server = super().server()
            server.remove_tool("search_documents")

            async def search_documents(query: str) -> dict[str, Any]:
                await recorder.block()
                return {}

            server.add_tool(search_documents, description="search")
            return server

    return create_app(
        chat_config(llm_settings()),
        open_llm=partial(create_llm_client, transport=httpx2.MockTransport(handle)),
        open_auth=FakeAuthApi().opener,
        open_session=(BlockingTool() if stage == "tool" else FakeMcp()).open_session,
    )


def start_question(port: int) -> socket.socket:
    body = json.dumps(answer_body()).encode()
    client = socket.create_connection(("127.0.0.1", port))
    client.sendall(
        (
            f"POST /api/chat/v1/answers HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n"
            f"Origin: http://127.0.0.1:{port}\r\nContent-Type: application/json\r\n"
            f"Authorization: {AUTHORIZATION['Authorization']}\r\n"
            f"Content-Length: {len(body)}\r\n\r\n"
        ).encode()
        + body
    )
    assert client.recv(1024).startswith(b"HTTP/1.1 200")
    return client


def has_logged(caplog: pytest.LogCaptureFixture, num_cancellations: int) -> bool:
    return caplog.text.count(CANCELLED_LOG_LINE) == num_cancellations


@pytest.mark.parametrize("stage", ["llm", "tool", "streaming"])
def test_closing_the_connection_cancels_the_work(
    stage: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    recorder = Recorder()

    with running_server(app_blocking_at(stage, recorder)) as port:
        # 繰り返しても、毎回取り消されて記録される。
        for num_questions in range(1, 4):
            recorder.reached = recorder.cancelled = False
            with start_question(port):
                wait_until(lambda: recorder.reached)
                assert not recorder.cancelled

            wait_until(lambda: recorder.cancelled, timeout_secs=2)
            wait_until(partial(has_logged, caplog, num_questions))


@pytest.mark.parametrize("stage", ["llm", "tool", "streaming"])
def test_stopping_the_server_cancels_the_work(stage: str) -> None:
    recorder = Recorder()

    with running_server(app_blocking_at(stage, recorder)) as port:
        client = start_question(port)
        wait_until(lambda: recorder.reached)
        started_at = time.monotonic()

    with client:
        assert recorder.cancelled
        # `running_server` の停止の期限は 1 秒。
        assert time.monotonic() - started_at < 5


class CloseRecordingStream(httpx2.AsyncByteStream):
    def __init__(self, body: bytes) -> None:
        self._body = body
        self.is_closed = False

    async def __aiter__(self):
        yield self._body

    async def aclose(self) -> None:
        self.is_closed = True


def unread_stream_response(stream: httpx2.AsyncByteStream) -> httpx2.Response:
    return httpx2.Response(200, headers={"content-type": "text/event-stream"}, stream=stream)


def test_cancelling_while_sending_to_a_stalled_browser_closes_the_llm_response() -> None:
    """受信が止まったブラウザ(CHAT-V-3)では、LLM の読み取りではなく送信待ちで取り消される。"""
    streaming = CloseRecordingStream(delta("x") + delta("y"))
    responses = [sse_response(search("a")), unread_stream_response(streaming)]

    async def main() -> None:
        is_stalled = anyio.Event()

        async def emit(chat_event: ChatEvent) -> None:
            if chat_event.event_name == "delta":
                is_stalled.set()
                await anyio.sleep_forever()

        transport = httpx2.MockTransport(lambda _: responses.pop(0))
        async with create_llm_client(connection, transport=transport) as llm:
            async with anyio.create_task_group() as tasks:
                tasks.start_soon(
                    partial(
                        answer_question,
                        AnswerRequest.model_validate(answer_body()),
                        llm=llm,
                        open_session=FakeMcp().open_session,
                        max_llm_calls=20,
                        emit=emit,
                    )
                )
                with anyio.fail_after(5):
                    await is_stalled.wait()
                tasks.cancel_scope.cancel()
            # ガベージコレクションを待たずに、取り消しの中で閉じていること。
            assert streaming.is_closed

    anyio.run(main)
