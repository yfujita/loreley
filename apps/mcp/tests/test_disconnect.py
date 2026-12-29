"""クライアントの切断で呼び出しが取り消され、同時数の枠が戻ること。

切断は HTTP の層で起きるので、uvicorn で起動して実際のソケットを閉じる。
SDK が切断で取り消すのは仕様 2026-07-28 の要求だけなので、その形式で送る。
"""

import json
import socket
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from functools import partial

import anyio
import httpx2
import pytest
import uvicorn

from loreley_mcp.config import McpConfig
from loreley_mcp.limits import MAX_CONCURRENT_CALLS, CallLimits
from loreley_mcp.search_api import create_search_api_client
from loreley_mcp.server import create_app
from tests.support import AUTHORIZATION

PROTOCOL_VERSION = "2026-07-28"
MCP_HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
    "MCP-Protocol-Version": PROTOCOL_VERSION,
    "Mcp-Method": "tools/call",
    "Mcp-Name": "list_sources",
} | AUTHORIZATION
CALL_BODY = json.dumps(
    {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "list_sources",
            "arguments": {},
            "_meta": {
                "io.modelcontextprotocol/protocolVersion": PROTOCOL_VERSION,
                "io.modelcontextprotocol/clientInfo": {"name": "test", "version": "0"},
                "io.modelcontextprotocol/clientCapabilities": {},
            },
        },
    }
).encode()


def wait_until(condition: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 5
    while not condition():
        assert time.monotonic() < deadline, "condition was not met in time"
        time.sleep(0.01)


@dataclass
class RunningServer:
    port: int
    limits: CallLimits
    release_backend: threading.Event = field(default_factory=threading.Event)
    num_backend_requests: int = 0

    def send_call(self) -> socket.socket:
        """応答を待たずに、接続を返す。"""
        headers = {"Host": f"127.0.0.1:{self.port}", "Content-Length": len(CALL_BODY)}
        lines = [f"{name}: {value}" for name, value in (headers | MCP_HEADERS).items()]
        head = "\r\n".join(["POST /mcp HTTP/1.1", *lines, "", ""])
        connection = socket.create_connection(("127.0.0.1", self.port))
        connection.sendall(head.encode() + CALL_BODY)
        return connection

    def call(self) -> dict:
        response = httpx2.post(
            f"http://127.0.0.1:{self.port}/mcp",
            content=CALL_BODY,
            headers=MCP_HEADERS,
            trust_env=False,
        )
        return response.json()["result"]


@pytest.fixture
def running(config: McpConfig) -> Iterator[RunningServer]:
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    server = RunningServer(port=listener.getsockname()[1], limits=CallLimits())

    async def search_api(_: httpx2.Request) -> httpx2.Response:
        server.num_backend_requests += 1
        while not server.release_backend.is_set():
            await anyio.sleep(0.01)
        return httpx2.Response(200, json={"items": []})

    app = create_app(
        config,
        open_search_api=partial(
            create_search_api_client, transport=httpx2.MockTransport(search_api)
        ),
        create_limits=lambda: server.limits,
    )
    uvicorn_server = uvicorn.Server(uvicorn.Config(app, log_config=None))
    thread = threading.Thread(target=uvicorn_server.run, kwargs={"sockets": [listener]})
    thread.start()
    wait_until(lambda: uvicorn_server.started)
    yield server
    server.release_backend.set()
    uvicorn_server.should_exit = True
    thread.join()
    listener.close()


def test_a_disconnect_during_a_call_frees_its_slot(running: RunningServer) -> None:
    connections = [running.send_call() for _ in range(MAX_CONCURRENT_CALLS)]
    wait_until(lambda: running.num_backend_requests == MAX_CONCURRENT_CALLS)

    for connection in connections:
        connection.close()

    wait_until(lambda: running.limits.concurrency_slot.value == MAX_CONCURRENT_CALLS)
    running.release_backend.set()
    assert running.call()["isError"] is False


def test_a_disconnect_while_waiting_for_a_slot_leaves_the_slots_intact(
    running: RunningServer,
) -> None:
    slot = running.limits.concurrency_slot
    executing = [running.send_call() for _ in range(MAX_CONCURRENT_CALLS)]
    wait_until(lambda: running.num_backend_requests == MAX_CONCURRENT_CALLS)
    waiting = running.send_call()
    wait_until(lambda: slot.statistics().tasks_waiting == 1)

    waiting.close()

    wait_until(lambda: slot.statistics().tasks_waiting == 0)
    running.release_backend.set()
    for connection in executing:
        connection.close()
    assert running.call()["isError"] is False
    wait_until(lambda: slot.value == MAX_CONCURRENT_CALLS)
    # 取り消された呼び出しは Search API に届かない。
    assert running.num_backend_requests == MAX_CONCURRENT_CALLS + 1
