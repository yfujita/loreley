"""テストの共通部品: LLM のスタブ(`httpx2` の transport)、メモリ内の MCP Server、実行の補助。"""

import json
import socket
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import partial
from typing import Any

import anyio
import httpx2
import uvicorn
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from loreley_chat.answer import answer_question
from loreley_chat.auth import GUEST_CREDENTIAL_PATH, open_auth_api
from loreley_chat.config import ChatConfig, LlmSettings
from loreley_chat.contract import AnswerRequest, ChatEvent
from loreley_chat.llm import LlmConnection, create_llm_client
from loreley_chat.mcp_client import open_mcp_session

DOC_ID = "a" * 64
OTHER_DOC_ID = "b" * 64
API_KEY = "test-api-key-0123456789"
LLM_HOST = "llm.invalid"
LLM_MODEL = "test-model"
# 形だけが正しいセッショントークン。
SESSION_TOKEN = "S" * 43
SESSION_COOKIE = {"Cookie": f"loreley_session={SESSION_TOKEN}"}
# 形だけが正しい guest の代理資格情報。
GUEST_TOKEN = "G" * 43


def llm_settings(**overrides: Any) -> LlmSettings:
    values: dict[str, Any] = {
        "base_url": f"http://{LLM_HOST}/v1",
        "api_key": API_KEY,
        "model": LLM_MODEL,
        "reasoning_effort": "",
        "max_calls": 20,
    }
    return LlmSettings(**values | overrides)


def chat_config(llm: LlmSettings | None, **overrides: Any) -> ChatConfig:
    values: dict[str, Any] = {
        "host": "127.0.0.1",
        "port": 8004,
        "log_level": "INFO",
        "mcp_url": "http://mcp.invalid:8003/mcp",
        "auth_api_url": "http://api.invalid:8080",
        "public_origin": "",
    }
    return ChatConfig(llm=llm, **values | overrides)


def answer_body(question: str = "質問", **overrides: Any) -> dict[str, Any]:
    body = {"question": question, "history": [], "llm_host": LLM_HOST, "llm_model": LLM_MODEL}
    return body | overrides


# --- LLM のスタブ ---


def event(type_: str, **data: Any) -> bytes:
    payload = json.dumps({"type": type_, **data}, ensure_ascii=False)
    return f"event: {type_}\ndata: {payload}\n\n".encode()


def delta(text: str, index: int = 0) -> bytes:
    return event("response.output_text.delta", output_index=index, delta=text)


def item_added(item: dict[str, Any], index: int = 0) -> bytes:
    return event("response.output_item.added", output_index=index, item=item)


def item_done(item: dict[str, Any], index: int = 0) -> bytes:
    return event("response.output_item.done", output_index=index, item=item)


def completed() -> bytes:
    return event("response.completed", response={"status": "completed"})


def function_call(name: str, arguments: Any, call_id: str = "call-1") -> dict[str, Any]:
    raw = arguments if isinstance(arguments, str) else json.dumps(arguments, ensure_ascii=False)
    return {"type": "function_call", "call_id": call_id, "name": name, "arguments": raw}


def calls(*items: dict[str, Any]) -> bytes:
    return b"".join(item_done(item, index) for index, item in enumerate(items)) + completed()


def search(query: str, call_id: str = "call-1") -> bytes:
    return calls(function_call("search_documents", {"query": query}, call_id))


def read(document_id: str = DOC_ID, call_id: str = "call-1", **extra: Any) -> bytes:
    arguments = {"document_id": document_id, **extra}
    return calls(function_call("get_document", arguments, call_id))


def text(*parts: str) -> bytes:
    return b"".join(delta(part) for part in parts) + completed()


def unread_response(
    status: int, body: bytes = b"", headers: dict[str, str] | None = None
) -> httpx2.Response:
    """実際の transport と同じく、本文を読んでいない応答。

    `content=` で作ると読み込み済みになり、逐次の読み取りと大きさの上限を通らない。
    """
    return httpx2.Response(status, headers=headers, stream=httpx2.ByteStream(body))


def error_response(status: int, **error: str) -> httpx2.Response:
    return unread_response(status, json.dumps({"error": error}).encode())


def sse_response(body: bytes) -> httpx2.Response:
    return unread_response(200, body, {"content-type": "text/event-stream"})


class ScriptedLlm:
    """呼び出しのたびに、用意した応答を順に返し、要求を記録する。最後の応答は繰り返す。"""

    def __init__(self, *responses: bytes | httpx2.Response | Exception) -> None:
        self._responses = list(responses)
        self.requests: list[httpx2.Request] = []
        self.transport = httpx2.MockTransport(self._handle)

    @property
    def bodies(self) -> list[dict[str, Any]]:
        return [json.loads(request.content) for request in self.requests]

    def _handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        index = min(len(self.requests), len(self._responses)) - 1
        response = self._responses[index]
        if isinstance(response, Exception):
            raise response
        if isinstance(response, bytes):
            return sse_response(response)
        # 同じ応答を繰り返し使うとき、前の読み取りの状態を持ち越さない。
        return httpx2.Response(
            response.status_code, headers=response.headers, stream=response.stream
        )


# --- 認証 API の差し替え ---


class FakeAuthApi:
    """`api` の `me` と、guest の代理資格情報の発行の代役。届いた要求を記録する。

    `respond` と `respond_guest_credential` を差し替える。既定では guest は無効。
    """

    def __init__(self) -> None:
        self.respond: Callable[[httpx2.Request], httpx2.Response] = lambda _: me_response()
        self.respond_guest_credential: Callable[[httpx2.Request], httpx2.Response] = lambda _: (
            httpx2.Response(401)
        )
        self.requests: list[httpx2.Request] = []

    @property
    def opener(self):
        return partial(open_auth_api, transport=httpx2.MockTransport(self._handle))

    def _handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        if request.url.path == GUEST_CREDENTIAL_PATH:
            return self.respond_guest_credential(request)
        return self.respond(request)


def guest_credential_response(**overrides: Any) -> httpx2.Response:
    credential = {"token": GUEST_TOKEN, "expires_at": "2026-12-30T10:00:00Z"}
    return httpx2.Response(200, json=credential | overrides)


def me_response(**overrides: Any) -> httpx2.Response:
    me = {"username": "tanaka", "role": "user", "password_change_required": False}
    return httpx2.Response(200, json=me | overrides)


# --- MCP Server の差し替え ---


def document(document_id: str = DOC_ID, **overrides: Any) -> dict[str, Any]:
    values = {
        "document_id": document_id,
        "source_id": "hr-docs",
        "title": "在宅勤務規程",
        "url": None,
        "path": "/data/remote-work.md",
        "content": "手当は月 5,000 円です。",
    }
    return values | overrides


def search_page(
    *document_ids: str, total: int | None = None, source_id: str = "hr-docs"
) -> dict[str, Any]:
    items = [
        {"document_id": document_id, "source_id": source_id, "title": "文書"}
        for document_id in document_ids
    ]
    return {"items": items, "total": len(items) if total is None else total}


Behavior = Callable[[dict[str, Any]], dict[str, Any]]


@dataclass
class FakeMcp:
    """3 つの Tool を持つ MCP Server。Tool の動きは差し替えられる。"""

    search: Behavior = lambda _: search_page(DOC_ID)
    get: Behavior = lambda arguments: document(arguments["document_id"])
    sources: Behavior = lambda _: {"items": []}
    tool_names: tuple[str, ...] = ("search_documents", "get_document", "list_sources")
    calls: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    num_sessions: int = 0
    # 接続を開くときに渡されたトークン。
    access_tokens: list[str] = field(default_factory=list)

    def server(self) -> MCPServer:
        server = MCPServer("fake", log_level=None)

        def run(name: str, behavior: Behavior, arguments: dict[str, Any]) -> dict[str, Any]:
            given = {key: value for key, value in arguments.items() if value is not None}
            self.calls.append((name, given))
            return behavior(given)

        async def search_documents(
            query: str,
            source_ids: list[str] | None = None,
            limit: int | None = None,
            offset: int | None = None,
        ) -> dict[str, Any]:
            arguments = {"query": query, "source_ids": source_ids, "limit": limit, "offset": offset}
            return run("search_documents", self.search, arguments)

        async def get_document(document_id: str, offset: int | None = None) -> dict[str, Any]:
            arguments = {"document_id": document_id, "offset": offset}
            return run("get_document", self.get, arguments)

        async def list_sources() -> dict[str, Any]:
            return run("list_sources", self.sources, {})

        async def another_tool() -> dict[str, Any]:
            return {}

        available = {
            function.__name__: function
            for function in (search_documents, get_document, list_sources, another_tool)
        }
        for name in self.tool_names:
            server.add_tool(available[name], description=f"{name} description")
        return server

    def open_session(self, access_token: str = SESSION_TOKEN):
        self.num_sessions += 1
        self.access_tokens.append(access_token)
        return open_mcp_session(
            "http://unused", access_token=access_token, in_memory_server=self.server()
        )


class UnreachableMcp(FakeMcp):
    """接続を受け付けない MCP Server。"""

    def open_session(self, access_token: str = SESSION_TOKEN):
        return open_mcp_session("http://127.0.0.1:1/mcp", access_token=access_token)


def tool_error(_: dict[str, Any]) -> dict[str, Any]:
    raise ToolError("The search service could not complete the request.")


def outcomes_in_turn(*outcomes: dict[str, Any] | None) -> Behavior:
    """呼び出しの順に結果を返す。`None` は Tool のエラー。"""
    remaining = list(outcomes)

    def behave(arguments: dict[str, Any]) -> dict[str, Any]:
        outcome = remaining.pop(0)
        return tool_error(arguments) if outcome is None else outcome

    return behave


# --- 実行 ---

connection = LlmConnection(
    base_url=f"http://{LLM_HOST}/v1", api_key=API_KEY, model=LLM_MODEL, reasoning_effort=""
)


def run_answer(
    llm: ScriptedLlm,
    mcp: FakeMcp | None = None,
    *,
    body: dict[str, Any] | None = None,
    max_llm_calls: int = 20,
    llm_connection: LlmConnection = connection,
) -> list[ChatEvent]:
    mcp = mcp or FakeMcp()
    events: list[ChatEvent] = []

    async def emit(chat_event: ChatEvent) -> None:
        events.append(chat_event)

    async def main() -> None:
        async with create_llm_client(llm_connection, transport=llm.transport) as client:
            await answer_question(
                AnswerRequest.model_validate(body or answer_body()),
                llm=client,
                open_session=mcp.open_session,
                max_llm_calls=max_llm_calls,
                emit=emit,
            )

    anyio.run(main)
    return events


def summary(events: list[ChatEvent]) -> list[tuple[str, Any]]:
    """イベントの並びを、比べやすい形にする。"""

    def value(chat_event: ChatEvent) -> Any:
        match chat_event.event_name:
            case "status":
                return str(chat_event.phase)
            case "delta":
                return chat_event.text
            case "done":
                return str(chat_event.outcome)
            case "error":
                return chat_event.error.code

    return [(chat_event.event_name, value(chat_event)) for chat_event in events]


def answer_text(events: list[ChatEvent]) -> str:
    """画面が組み立てる回答: 最後の `status` より後の `delta` の連結(CA 3.2)。"""
    parts: list[str] = []
    for chat_event in events:
        if chat_event.event_name == "status":
            parts = []
        elif chat_event.event_name == "delta":
            parts.append(chat_event.text)
    return "".join(parts)


def mock_llm_opener(llm: ScriptedLlm):
    return partial(create_llm_client, transport=llm.transport)


@contextmanager
def running_server(app: Any) -> Iterator[int]:
    """実際の uvicorn を別スレッドで動かす。切断やログは、メモリ内の呼び出しでは確かめられない。"""
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    server = uvicorn.Server(
        uvicorn.Config(app, log_config=None, access_log=False, timeout_graceful_shutdown=1)
    )
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    try:
        wait_until(lambda: server.started)
        yield listener.getsockname()[1]
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        listener.close()


def wait_until(condition: Callable[[], object], timeout_secs: float = 5.0) -> None:
    deadline = time.monotonic() + timeout_secs
    while not condition():
        assert time.monotonic() < deadline, "the condition was not met in time"
        time.sleep(0.01)
