import tomllib
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import httpx2
import pytest
from starlette.testclient import TestClient

from loreley_mcp import __version__
from loreley_mcp.config import McpConfig
from loreley_mcp.server import MAX_REQUEST_BODY_BYTES, create_app
from tests.support import AUTHORIZATION

BASE_URL = "http://127.0.0.1:8003"
MCP_HEADERS = {"Accept": "application/json, text/event-stream"} | AUTHORIZATION
INITIALIZE_REQUEST = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-11-25",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "0"},
    },
}


@pytest.fixture
def client(config: McpConfig) -> Iterator[TestClient]:
    with TestClient(create_app(config), base_url=BASE_URL) as test_client:
        yield test_client


def post_initialize(client: TestClient, **headers: str) -> httpx2.Response:
    return client.post("/mcp", json=INITIALIZE_REQUEST, headers=MCP_HEADERS | headers)


@pytest.mark.parametrize("host", ["127.0.0.1:8003", "localhost:8003", "[::1]:8003"])
def test_a_loopback_host_without_origin_is_accepted(client: TestClient, host: str) -> None:
    response = post_initialize(client, Host=host)

    assert response.status_code == 200
    assert response.json()["result"]["serverInfo"] == {"name": "loreley", "version": __version__}


@pytest.mark.parametrize("host", ["evil.example.test", "mcp:8003", "127.0.0.1.evil.test:8003"])
def test_a_non_loopback_host_is_rejected(client: TestClient, host: str) -> None:
    assert post_initialize(client, Host=host).status_code == 421


@pytest.fixture
def client_with_allowed_host(config: McpConfig) -> Iterator[TestClient]:
    app = create_app(replace(config, allowed_hosts=("mcp:8003",)))
    with TestClient(app, base_url=BASE_URL) as test_client:
        yield test_client


@pytest.mark.parametrize("host", ["mcp:8003", "127.0.0.1:8003", "localhost:8003", "[::1]:8003"])
def test_a_configured_host_is_accepted_along_with_loopback(
    client_with_allowed_host: TestClient, host: str
) -> None:
    assert post_initialize(client_with_allowed_host, Host=host).status_code == 200


@pytest.mark.parametrize("host", ["mcp", "mcp:80", "mcp.example:8003"])
def test_a_host_that_differs_from_the_configured_one_is_rejected(
    client_with_allowed_host: TestClient, host: str
) -> None:
    assert post_initialize(client_with_allowed_host, Host=host).status_code == 421


def test_a_configured_host_does_not_allow_its_origin(
    client_with_allowed_host: TestClient,
) -> None:
    response = post_initialize(client_with_allowed_host, Host="mcp:8003", Origin="http://mcp:8003")

    assert response.status_code == 403


@pytest.mark.parametrize("origin", ["http://evil.example.test", "http://localhost:3000"])
def test_every_origin_is_rejected_by_default(client: TestClient, origin: str) -> None:
    assert post_initialize(client, Origin=origin).status_code == 403


def test_a_configured_origin_is_accepted(config: McpConfig) -> None:
    app = create_app(replace(config, allowed_origins=("http://localhost:*",)))

    with TestClient(app, base_url=BASE_URL) as client:
        assert post_initialize(client, Origin="http://localhost:3000").status_code == 200
        assert post_initialize(client, Origin="http://127.0.0.1:3000").status_code == 403


def test_a_trailing_slash_is_not_redirected(client: TestClient) -> None:
    response = client.post(
        "/mcp/", json=INITIALIZE_REQUEST, headers=MCP_HEADERS, follow_redirects=False
    )

    assert response.status_code == 404


def test_a_too_large_request_body_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/mcp",
        content=b" " * (MAX_REQUEST_BODY_BYTES + 1),
        headers=MCP_HEADERS | {"Content-Type": "application/json"},
    )

    assert response.status_code == 413


def test_healthz_is_not_subject_to_host_and_origin_checks(client: TestClient) -> None:
    response = client.get(
        "/healthz", headers={"Host": "mcp:8003", "Origin": "http://evil.example.test"}
    )

    assert (response.status_code, response.text) == (200, "ok")


def test_the_version_matches_pyproject() -> None:
    pyproject = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text())

    assert __version__ == pyproject["project"]["version"]
