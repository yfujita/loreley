import logging
from unittest.mock import AsyncMock

import anyio
import pytest
from starlette.testclient import TestClient
from starlette.types import Receive, Scope, Send

from loreley_mcp.access_log import AccessLogMiddleware


async def ok_app(scope: Scope, receive: Receive, send: Send) -> None:
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"ok"})


async def failing_app(scope: Scope, receive: Receive, send: Send) -> None:
    raise RuntimeError("boom-detail")


async def failing_after_start_app(scope: Scope, receive: Receive, send: Send) -> None:
    await send({"type": "http.response.start", "status": 200, "headers": []})
    raise RuntimeError("boom-detail")


@pytest.fixture(autouse=True)
def capture_debug(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="loreley_mcp.access")


@pytest.mark.parametrize(
    ("path", "logged_path", "level"),
    [
        ("/mcp", "/mcp", logging.INFO),
        ("/healthz", "/healthz", logging.DEBUG),
        ("/SENTINEL-PATH?q=SENTINEL", "-", logging.INFO),
    ],
)
def test_a_request_is_logged_without_an_unknown_path(
    caplog: pytest.LogCaptureFixture, path: str, logged_path: str, level: int
) -> None:
    TestClient(AccessLogMiddleware(ok_app)).get(path)

    [record] = [r for r in caplog.records if r.name == "loreley_mcp.access"]
    assert record.levelno == level
    assert record.getMessage().startswith(f"GET {logged_path} 200 ")
    assert "SENTINEL" not in record.getMessage()


def test_a_request_cancelled_before_the_response_is_logged_without_a_status(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def never_responding_app(scope: Scope, receive: Receive, send: Send) -> None:
        await anyio.sleep_forever()

    async def main() -> None:
        scope = {"type": "http", "method": "POST", "path": "/mcp"}
        # 期限が 0 なので、アプリの最初の待ちで取り消される。
        with anyio.move_on_after(0):
            await AccessLogMiddleware(never_responding_app)(scope, AsyncMock(), AsyncMock())

    anyio.run(main)

    assert "POST /mcp - " in caplog.text


def test_an_unexpected_error_is_logged_with_its_traceback_and_becomes_500(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # `TestClient` は、アプリから例外が出れば送出し直すので、吸収したことも分かる。
    response = TestClient(AccessLogMiddleware(failing_app)).post("/mcp")

    assert response.status_code == 500
    assert response.text == "Internal Server Error"
    assert "RuntimeError: boom-detail" in caplog.text
    assert "Traceback" in caplog.text
    assert "POST /mcp 500 " in caplog.text


def test_an_error_after_the_response_has_started_is_only_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    TestClient(AccessLogMiddleware(failing_after_start_app)).get("/mcp")

    assert "RuntimeError: boom-detail" in caplog.text
    assert "GET /mcp 200 " in caplog.text
