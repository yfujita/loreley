"""実際の HTTP 越しの MCP の接続(CAA 4.2・5.5)。"""

import asyncio
import socket
import time
from collections.abc import Iterator
from contextlib import contextmanager

import anyio
import pytest
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from loreley_chat import mcp_client
from loreley_chat.mcp_client import McpFailureError, open_mcp_session
from tests.support import running_server, wait_until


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
    async with open_mcp_session(url) as session:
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
        async with open_mcp_session(url) as session:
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
