"""公開範囲: publish は `mcp` の 127.0.0.1 だけで、そこから Admin API・Search API に届かない。
不正な Origin・Host は拒否する。
"""

import httpx2
import pytest

from support import MCP_ENDPOINT, MCP_URL, published_ports

LIST_TOOLS_REQUEST = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
ACCEPT = {"Accept": "application/json, text/event-stream"}


def test_mcp_is_published_only_on_loopback() -> None:
    assert published_ports("mcp") == {"8003/tcp": [{"HostIp": "127.0.0.1", "HostPort": "8003"}]}


def test_api_is_not_published() -> None:
    assert published_ports("api") == {}


@pytest.mark.parametrize(
    "path",
    [
        "/api/admin/v1/sources",
        "/api/search/v1/sources",
        "/api/search/v1/documents",
        "/mcp/../api/admin/v1/sources",
    ],
)
def test_the_published_port_does_not_reach_the_api(path: str) -> None:
    # `httpx2` は `..` を畳むので、生のパスのまま送る。
    url = httpx2.URL(MCP_URL).copy_with(raw_path=path.encode())

    response = httpx2.get(url, trust_env=False)

    assert response.status_code == 404


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({}, 200),
        ({"Origin": "http://evil.example"}, 403),
        # 既定の許可リストは空なので、ローカルの Origin も拒否する。
        ({"Origin": "http://localhost:3000"}, 403),
        ({"Host": "evil.example"}, 421),
    ],
    ids=["no-origin", "foreign-origin", "local-origin", "foreign-host"],
)
def test_origin_and_host_are_checked_on_the_published_port(
    headers: dict[str, str], status: int
) -> None:
    response = httpx2.post(
        MCP_ENDPOINT, json=LIST_TOOLS_REQUEST, headers=ACCEPT | headers, trust_env=False
    )

    assert response.status_code == status
