"""ログに出るもの・出ないもの(MA 9 章の表)。

uvicorn を `LOG_LEVEL=DEBUG` で別プロセスとして起動し、stdout・stderr に実際に出た全文を調べる。
"""

import json
import os
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest

from tests.support import (
    API_TOKEN,
    AUTHORIZATION,
    DOCUMENT_ID,
    document,
    search_item,
    search_page,
    source,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HOST_MARKER = "hostsentinel-7q.test"
TITLE_MARKER = "TITLE-SENTINEL-7Q"
BODY_MARKER = "BODY-SENTINEL-7Q"
MISSING_DOCUMENT_ID = "0" * 64
HUGE_DOCUMENT_ID = "f" * 64
# 正常系と業務エラーの呼び出しのうち、回数に数えるもの。次の 1 回が回数制限になる。
NUM_COUNTED_CALLS = 6


class FakeSearchApi(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        url = urlsplit(self.path)
        query = parse_qs(url.query).get("q", [""])[0]
        document_id = url.path.rsplit("/", 1)[-1]
        item = search_item(title=TITLE_MARKER, digest=[BODY_MARKER], summary=BODY_MARKER)
        error = {"code": "invalid_request", "message": BODY_MARKER}

        if query == "drop":
            self.close_connection = True
        elif query == "slow":
            time.sleep(1)
        elif query == "bad":
            self._send(400, {"error": error})
        elif query == "server-error":
            self._send(500, {"error": {"code": "internal", "message": BODY_MARKER}})
        elif query == "wrong-shape":
            self._send(200, {"items": BODY_MARKER})
        elif url.path.endswith("/documents"):
            self._send(200, search_page(item))
        elif url.path.endswith("/sources"):
            self._send(200, {"items": [source(description=BODY_MARKER)]})
        elif document_id == MISSING_DOCUMENT_ID:
            self._send(404, {"error": error | {"code": "document_not_found"}})
        else:
            repeat = 3000 if document_id == HUGE_DOCUMENT_ID else 1
            self._send(200, document(title=TITLE_MARKER, content=BODY_MARKER * repeat))

    def _send(self, status: int, body: Any) -> None:
        content = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, *args: Any) -> None:
        pass


@pytest.fixture(scope="module")
def search_api_port() -> Iterator[int]:
    with ThreadingHTTPServer(("127.0.0.1", 0), FakeSearchApi) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        yield server.server_port
        server.shutdown()
        thread.join()


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def server_environment(search_api_port: int, port: int, **extra: str) -> dict[str, str]:
    inherited = {k: v for k, v in os.environ.items() if not k.startswith("LORELEY_MCP_")}
    return (
        inherited
        | {
            "PYTHONPATH": os.pathsep.join([str(PROJECT_ROOT / "src"), str(PROJECT_ROOT)]),
            "PYTHONUNBUFFERED": "1",
            "LORELEY_MCP_PORT": str(port),
            "LORELEY_MCP_LOG_LEVEL": "DEBUG",
            "LORELEY_MCP_SEARCH_API_URL": f"http://{HOST_MARKER}:{search_api_port}",
            "TEST_FAKE_HOST": HOST_MARKER,
            "TEST_BURST_CALLS": "100",
        }
        | extra
    )


@dataclass
class ServerProcess:
    port: int
    output_path: Path

    def call(self, name: str, arguments: dict[str, Any]) -> str:
        """応答の本文全体を返す。"""
        response = httpx2.post(
            f"http://127.0.0.1:{self.port}/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            },
            headers={"Accept": "application/json, text/event-stream"} | AUTHORIZATION,
            timeout=20,
            trust_env=False,
        )
        assert response.status_code == 200, response.text
        return response.text

    def output(self) -> str:
        return self.output_path.read_text()


def is_healthy(port: int) -> bool:
    try:
        return httpx2.get(f"http://127.0.0.1:{port}/healthz", trust_env=False).is_success
    except httpx2.TransportError:
        return False


@contextmanager
def running_server(search_api_port: int, output_path: Path, **env: str) -> Iterator[ServerProcess]:
    port = free_port()
    with output_path.open("w") as output:
        process = subprocess.Popen(
            [sys.executable, "-m", "tests.launch_server"],
            cwd=PROJECT_ROOT,
            env=server_environment(search_api_port, port, **env),
            stdout=output,
            stderr=subprocess.STDOUT,
        )
    try:
        deadline = time.monotonic() + 20
        while not is_healthy(port):
            assert process.poll() is None and time.monotonic() < deadline, output_path.read_text()
            time.sleep(0.05)
        yield ServerProcess(port, output_path)
    finally:
        process.terminate()
        process.wait(timeout=20)


def test_normal_calls_and_business_errors_log_no_document_text_or_connection_setting(
    search_api_port: int, tmp_path: Path
) -> None:
    calls = [
        ("search_documents", {"query": "expense"}, "result=ok"),
        ("get_document", {"document_id": DOCUMENT_ID}, "result=ok"),
        ("list_sources", {}, "result=ok"),
        ("search_documents", {"query": "bad"}, "result=invalid_request"),
        ("get_document", {"document_id": MISSING_DOCUMENT_ID}, "result=not_found"),
        ("get_document", {"document_id": HUGE_DOCUMENT_ID}, "result=too_large"),
        ("list_sources", {}, "result=rate_limited"),
    ]
    assert len(calls) == NUM_COUNTED_CALLS + 1

    env = {"TEST_BURST_CALLS": str(NUM_COUNTED_CALLS)}
    with running_server(search_api_port, tmp_path / "output.log", **env) as server:
        responses = [server.call(name, arguments) for name, arguments, _ in calls]
    output = server.output()

    # 目印が応答には現れること(ログに出ないことの確認が空振りでないこと)。
    assert TITLE_MARKER in responses[0]
    assert BODY_MARKER in responses[1]
    logged = [line for line in output.splitlines() if "loreley_mcp.tools tool=" in line]
    assert len(logged) == len(calls)
    for line, (name, _, outcome) in zip(logged, calls, strict=True):
        assert f"tool={name} {outcome}" in line
    for marker in (HOST_MARKER, TITLE_MARKER, BODY_MARKER, API_TOKEN):
        assert marker not in output
    assert "Traceback" not in output


@pytest.mark.parametrize(
    ("name", "arguments", "causes"),
    [
        ("search_documents", {"query": "drop"}, ["Traceback", "RemoteProtocolError:"]),
        ("search_documents", {"query": "slow"}, ["Traceback", "ReadTimeout"]),
        ("search_documents", {"query": "server-error"}, ["Traceback", "status=500"]),
        ("search_documents", {"query": "wrong-shape"}, ["Traceback", "ValidationError:"]),
        (
            "list_sources",
            {"offset": 901},
            ["Traceback", "RuntimeError: INTERNAL-EXCEPTION-MARKER"],
        ),
        # SDK の戻り値の変換の失敗は、SDK の記録で原因が分かる。
        ("list_sources", {"offset": 902}, ["Traceback", "BROKEN-OUTPUT-MARKER"]),
    ],
    ids=["connection", "timeout", "status-500", "wrong-shape", "internal", "output-conversion"],
)
def test_a_failure_logs_its_cause_without_returning_it(
    search_api_port: int,
    tmp_path: Path,
    name: str,
    arguments: dict[str, Any],
    causes: list[str],
) -> None:
    with running_server(search_api_port, tmp_path / "output.log") as server:
        response = server.call(name, arguments)
    output = server.output()

    assert json.loads(response)["result"]["isError"] is True
    assert " ERROR " in output
    for cause in causes:
        assert cause in output
    assert API_TOKEN not in output
    for hidden in (
        HOST_MARKER,
        BODY_MARKER,
        "Traceback",
        "RemoteProtocolError",
        "ReadTimeout",
        "INTERNAL-EXCEPTION-MARKER",
        "BROKEN-OUTPUT-MARKER",
    ):
        assert hidden not in response


def test_a_refused_connection_logs_its_cause_without_returning_the_host(
    search_api_port: int, tmp_path: Path
) -> None:
    # 待ち受けのないポートに向ける。
    env = {"LORELEY_MCP_SEARCH_API_URL": f"http://{HOST_MARKER}:{free_port()}"}

    with running_server(search_api_port, tmp_path / "output.log", **env) as server:
        response = server.call("list_sources", {})
    output = server.output()

    assert json.loads(response)["result"]["isError"] is True
    assert "Traceback" in output
    assert "ConnectError" in output
    assert HOST_MARKER not in response


def test_a_startup_failure_logs_its_cause(search_api_port: int, tmp_path: Path) -> None:
    env = server_environment(search_api_port, free_port(), TEST_FAIL_STARTUP="1")

    completed = subprocess.run(
        [sys.executable, "-m", "tests.launch_server"],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )

    output = completed.stdout + completed.stderr
    assert completed.returncode != 0
    assert "Traceback" in output
    assert "RuntimeError: STARTUP-EXCEPTION-MARKER" in output
