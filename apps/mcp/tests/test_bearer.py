"""入口の Bearer の検査と、呼び出し元のトークンの Search API への受け渡し。

受け渡しは HTTP の要求のヘッダーから始まるので、uvicorn で起動して確かめる。
"""

import json
import socket
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass
from functools import partial

import anyio
import httpx2
import pytest
import uvicorn
from starlette.testclient import TestClient

from loreley_mcp.bearer import bearer_token
from loreley_mcp.config import McpConfig
from loreley_mcp.limits import BURST_CALLS, CallLimits
from loreley_mcp.search_api import create_search_api_client
from loreley_mcp.server import create_app
from tests.support import API_TOKEN, SESSION_TOKEN

BASE_URL = "http://127.0.0.1:8003"
MCP_HEADERS = {"Accept": "application/json, text/event-stream"}
CALL_REQUEST = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "tools/call",
    "params": {"name": "list_sources", "arguments": {}},
}


@pytest.mark.parametrize(
    ("authorization", "token"),
    [
        (f"Bearer {API_TOKEN}", API_TOKEN),
        (f"Bearer {SESSION_TOKEN}", SESSION_TOKEN),
        (f"bearer {SESSION_TOKEN}", SESSION_TOKEN),
        (f"Basic {SESSION_TOKEN}", None),
        (SESSION_TOKEN, None),
        ("Bearer", None),
        ("Bearer ", None),
        (f"Bearer {SESSION_TOKEN[:-1]}", None),
        (f"Bearer {SESSION_TOKEN}A", None),
        (f"Bearer other_{SESSION_TOKEN}", None),
        (f"Bearer {SESSION_TOKEN[:-1]}=", None),
        (f"Bearer {SESSION_TOKEN} extra", None),
    ],
)
def test_only_a_well_formed_bearer_token_is_taken(authorization: str, token: str | None) -> None:
    assert bearer_token({"authorization": authorization}) == token


@pytest.mark.parametrize("headers", [None, {}])
def test_there_is_no_token_without_the_header(headers: dict[str, str] | None) -> None:
    assert bearer_token(headers) is None


@pytest.fixture
def client(config: McpConfig) -> Iterator[TestClient]:
    with TestClient(create_app(config), base_url=BASE_URL) as test_client:
        yield test_client


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/mcp"),
        ("GET", "/mcp"),
        ("DELETE", "/mcp"),
        ("POST", "/mcp/"),
        ("GET", "/healthz/"),
        ("GET", "/HEALTHZ"),
        ("GET", "/"),
        ("GET", "/unknown"),
    ],
)
def test_every_path_but_healthz_requires_a_token(
    client: TestClient, method: str, path: str
) -> None:
    response = client.request(method, path, headers=MCP_HEADERS, follow_redirects=False)

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_healthz_does_not_require_a_token(client: TestClient) -> None:
    assert client.get("/healthz").status_code == 200


def test_the_token_is_checked_before_the_host(client: TestClient) -> None:
    response = client.post(
        "/mcp", json=CALL_REQUEST, headers=MCP_HEADERS | {"Host": "evil.example.test"}
    )

    assert response.status_code == 401


def test_separate_requests_with_the_same_token_share_one_call_limit(config: McpConfig) -> None:
    """guest は全員が同じ代理資格情報を使うので、質問や接続を増やしても枠は増えない。"""
    search_api = httpx2.MockTransport(lambda _: httpx2.Response(200, json={"items": []}))
    app = create_app(
        config,
        open_search_api=partial(create_search_api_client, transport=search_api),
        create_limits=partial(CallLimits, clock=lambda: 0.0),
    )

    with TestClient(app, base_url=BASE_URL) as client:

        def is_accepted(token: str) -> bool:
            headers = MCP_HEADERS | {"Authorization": f"Bearer {token}"}
            result = client.post("/mcp", json=CALL_REQUEST, headers=headers).json()["result"]
            return not result.get("isError", False)

        assert all(is_accepted(SESSION_TOKEN) for _ in range(BURST_CALLS))
        assert not is_accepted(SESSION_TOKEN)
        assert is_accepted(API_TOKEN)


@dataclass
class RunningServer:
    port: int

    async def call_list_sources(self, client: httpx2.AsyncClient, token: str) -> dict:
        response = await client.post(
            f"http://127.0.0.1:{self.port}/mcp",
            json=CALL_REQUEST,
            headers=MCP_HEADERS | {"Authorization": f"Bearer {token}"},
        )
        return response.json()["result"]


@dataclass
class EchoSearchApi:
    """受け取った `Authorization` を、データソースの説明に入れて返す。"""

    num_expected_requests: int
    num_requests: int = 0

    async def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.num_requests += 1
        # 全部の要求がそろってから返し、呼び出しが重なった状態を作る。
        with anyio.fail_after(5):
            while self.num_requests < self.num_expected_requests:
                await anyio.sleep(0.01)
        source = {
            "source_id": "handbook",
            "connector_type": "filesystem",
            "description": request.headers.get("authorization"),
            "status": "enabled",
            "document_count": 1,
            "last_crawl": None,
            "last_completed_at": None,
        }
        return httpx2.Response(200, content=json.dumps({"items": [source]}))


@pytest.fixture
def search_api() -> EchoSearchApi:
    return EchoSearchApi(num_expected_requests=2)


@pytest.fixture
def running(config: McpConfig, search_api: EchoSearchApi) -> Iterator[RunningServer]:
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    app = create_app(
        config,
        open_search_api=partial(
            create_search_api_client, transport=httpx2.MockTransport(search_api.handle)
        ),
    )
    server = uvicorn.Server(uvicorn.Config(app, log_config=None))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]})
    thread.start()
    deadline = time.monotonic() + 5
    while not server.started:
        assert time.monotonic() < deadline, "the server did not start in time"
        time.sleep(0.01)
    yield RunningServer(listener.getsockname()[1])
    server.should_exit = True
    thread.join()
    listener.close()


def test_concurrent_calls_reach_the_search_api_with_their_own_token(
    running: RunningServer,
) -> None:
    received: dict[str, str] = {}

    async def call(client: httpx2.AsyncClient, token: str) -> None:
        result = await running.call_list_sources(client, token)
        received[token] = result["structuredContent"]["items"][0]["description"]

    async def main() -> None:
        async with (
            httpx2.AsyncClient(trust_env=False) as client,
            anyio.create_task_group() as tasks,
        ):
            tasks.start_soon(call, client, API_TOKEN)
            tasks.start_soon(call, client, SESSION_TOKEN)

    anyio.run(main)

    assert received == {token: f"Bearer {token}" for token in (API_TOKEN, SESSION_TOKEN)}
