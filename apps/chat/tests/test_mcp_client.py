"""実際の HTTP 越しの MCP の接続(CAA 4.2・5.5)。"""

import asyncio
import socket
import time
from collections.abc import Iterator
from contextlib import contextmanager

import anyio
import httpx2
import pytest
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.datastructures import Headers
from starlette.responses import RedirectResponse

from loreley_chat import mcp_client
from loreley_chat.mcp_client import McpFailureError, open_mcp_session
from tests.support import (
    DELEGATED_TOKEN,
    FakeMcp,
    ScriptedLlm,
    read,
    run_answer,
    running_server,
    summary,
    text,
    wait_until,
)


def http_app(server: MCPServer, allowed_hosts: list[str]):
    return server.streamable_http_app(
        stateless_http=True,
        json_response=True,
        json_cancel_on_disconnect=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True, allowed_hosts=allowed_hosts
        ),
    )


@contextmanager
def silent_listener() -> Iterator[int]:
    """接続は受けるが、何も返さない。"""
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(8)
        yield listener.getsockname()[1]


async def call(url: str, name: str = "echo", arguments: dict | None = None):
    async with open_mcp_session(url, access_token=DELEGATED_TOKEN) as session:
        definitions = await session.list_tools()
        result = await session.call_tool(name, arguments or {"value": "x"})
    return definitions, result


def echo_server() -> MCPServer:
    server = MCPServer("fake", log_level=None)

    async def echo(value: str) -> dict[str, str]:
        return {"value": value}

    server.add_tool(echo, description="echo")
    return server


def test_the_tools_are_listed_and_called_over_http() -> None:
    with running_server(http_app(echo_server(), ["127.0.0.1:*"])) as port:
        definitions, result = anyio.run(call, f"http://127.0.0.1:{port}/mcp")

    assert [(d.name, d.description) for d in definitions] == [("echo", "echo")]
    assert "value" in definitions[0].input_schema["properties"]
    assert result.content == {"value": "x"}


def test_every_request_carries_the_token_of_the_session() -> None:
    app = http_app(echo_server(), ["127.0.0.1:*"])
    received: list[str | None] = []

    async def record(scope, receive, send) -> None:
        if scope["type"] == "http":
            received.append(Headers(scope=scope).get("authorization"))
        await app(scope, receive, send)

    with running_server(record) as port:
        anyio.run(call, f"http://127.0.0.1:{port}/mcp")

    assert received
    assert set(received) == {f"Bearer {DELEGATED_TOKEN}"}


def test_a_rejected_host_is_a_failure() -> None:
    with (
        running_server(http_app(echo_server(), ["mcp:8003"])) as port,
        pytest.raises(McpFailureError),
    ):
        anyio.run(call, f"http://127.0.0.1:{port}/mcp")


def test_a_refused_connection_is_a_failure() -> None:
    with socket.socket() as unused:
        unused.bind(("127.0.0.1", 0))
        port = unused.getsockname()[1]
        with pytest.raises(McpFailureError):
            anyio.run(call, f"http://127.0.0.1:{port}/mcp")


def test_a_silent_server_times_out(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mcp_client, "IDLE_TIMEOUT_SECONDS", 0.3)

    with silent_listener() as port:
        started_at = time.monotonic()
        with pytest.raises(McpFailureError):
            anyio.run(call, f"http://127.0.0.1:{port}/mcp")

    assert time.monotonic() - started_at < 5


def test_an_exception_of_the_body_is_not_wrapped() -> None:
    class BodyError(Exception):
        pass

    async def main(url: str) -> None:
        async with open_mcp_session(url, access_token=DELEGATED_TOKEN) as session:
            await session.list_tools()
            raise BodyError

    with (
        running_server(http_app(echo_server(), ["127.0.0.1:*"])) as port,
        pytest.raises(BodyError),
    ):
        anyio.run(main, f"http://127.0.0.1:{port}/mcp")


def test_cancelling_the_caller_cancels_the_running_tool() -> None:
    started: list[bool] = []
    cancelled: list[bool] = []
    server = MCPServer("fake", log_level=None)

    async def echo(value: str) -> dict[str, str]:
        started.append(True)
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            cancelled.append(True)
            raise
        return {"value": value}

    server.add_tool(echo, description="echo")

    async def main(url: str) -> None:
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(call, url)
            with anyio.fail_after(5):
                while not started:
                    await anyio.sleep(0.01)
            tasks.cancel_scope.cancel()

    with running_server(http_app(server, ["127.0.0.1:*"])) as port:
        anyio.run(main, f"http://127.0.0.1:{port}/mcp")
        wait_until(lambda: cancelled, timeout_secs=2)


class Unreached(Exception):
    pass


async def slow_get_document(document_id: str) -> dict[str, str]:
    await asyncio.sleep(4)
    return {}


def answer_over_http(url: str, llm: ScriptedLlm) -> list[tuple[str, object]]:
    class HttpMcp(FakeMcp):
        def open_session(self, access_token: str = DELEGATED_TOKEN):
            return open_mcp_session(url, access_token=DELEGATED_TOKEN)

    return summary(run_answer(llm, HttpMcp()))


def three_tool_server(get_document=None, **tool_options: bool) -> MCPServer:
    server = FakeMcp().server()
    if get_document:
        server.remove_tool("get_document")
        server.add_tool(get_document, name="get_document", description="get", **tool_options)
    return server


@pytest.mark.parametrize("cause", ["deadline", "exception"])
def test_a_failure_during_a_call_ends_the_answer(
    cause: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    if cause == "deadline":
        monkeypatch.setattr(mcp_client, "IDLE_TIMEOUT_SECONDS", 1)
    else:

        async def broken_call(*_: object, **__: object) -> None:
            raise RuntimeError("broken")

        monkeypatch.setattr(mcp_client.Client, "call_tool", broken_call)
    llm = ScriptedLlm(read(), text("答え"))

    server = three_tool_server(slow_get_document)
    with running_server(http_app(server, ["127.0.0.1:*"])) as port:
        events = answer_over_http(f"http://127.0.0.1:{port}/mcp", llm)

    assert events[-1] == ("error", "search_failed")
    assert len(llm.requests) == 1


def test_a_result_without_structured_content_ends_the_answer() -> None:
    async def get_document(document_id: str) -> str:
        return "text only"

    llm = ScriptedLlm(read(), text("答え"))
    server = three_tool_server(get_document, structured_output=False)

    with running_server(http_app(server, ["127.0.0.1:*"])) as port:
        events = answer_over_http(f"http://127.0.0.1:{port}/mcp", llm)

    assert events[-1] == ("error", "search_failed")
    assert len(llm.requests) == 1


def test_a_failure_while_closing_keeps_the_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    close = mcp_client.Client.__aexit__

    async def close_and_fail(self: object, *args: object) -> None:
        await close(self, *args)
        raise RuntimeError("teardown")

    monkeypatch.setattr(mcp_client.Client, "__aexit__", close_and_fail)

    events = run_answer(ScriptedLlm(text("答え")))

    assert summary(events)[-2:] == [("delta", "答え"), ("done", "no_citation")]


def test_a_connection_closed_without_an_exception_is_a_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """SDK の内部の取り消しで本体が打ち切られ、何も送出されない場合。"""

    class SelfCancellingClient:
        def __init__(self, *_: object, **__: object) -> None:
            self._scope = anyio.CancelScope()

        async def __aenter__(self) -> "SelfCancellingClient":
            self._scope.__enter__()
            return self

        async def __aexit__(self, *args: object) -> bool | None:
            return self._scope.__exit__(*args)

        async def list_tools(self) -> None:
            self._scope.cancel()
            await anyio.sleep(1)

    monkeypatch.setattr(mcp_client, "Client", SelfCancellingClient)

    async def main() -> None:
        async with open_mcp_session(
            "http://127.0.0.1:1/mcp", access_token=DELEGATED_TOKEN
        ) as session:
            await session.list_tools()
            raise Unreached

    with pytest.raises(McpFailureError, match="closed"):
        anyio.run(main)


def test_the_proxy_environment_is_not_used(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(name, raising=False)
    for name in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.setenv(name, "http://127.0.0.1:1")

    with running_server(http_app(echo_server(), ["127.0.0.1:*"])) as port:
        _, result = anyio.run(call, f"http://127.0.0.1:{port}/mcp")

    assert result.content == {"value": "x"}


def test_a_redirect_is_not_followed() -> None:
    with running_server(http_app(echo_server(), ["127.0.0.1:*"])) as port:
        target = f"http://127.0.0.1:{port}/mcp"

        async def redirect(scope, receive, send) -> None:
            if scope["type"] == "http":
                await RedirectResponse(target, status_code=307)(scope, receive, send)

        with (
            running_server(redirect) as redirect_port,
            pytest.raises(McpFailureError),
        ):
            anyio.run(call, f"http://127.0.0.1:{redirect_port}/mcp")


def test_the_http_client_given_to_the_sdk_does_not_follow_redirects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """SDK は今は自分でも追わないので、上のテストは、この設定を外しても通る。"""
    given: list[httpx2.AsyncClient] = []
    connect = mcp_client.streamable_http_client

    def record(url: str, *, http_client: httpx2.AsyncClient):
        given.append(http_client)
        return connect(url, http_client=http_client)

    monkeypatch.setattr(mcp_client, "streamable_http_client", record)

    with running_server(http_app(echo_server(), ["127.0.0.1:*"])) as port:
        anyio.run(call, f"http://127.0.0.1:{port}/mcp")

    assert [client.follow_redirects for client in given] == [False]
