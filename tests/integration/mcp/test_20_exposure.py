"""公開範囲と入口の認証: publish は `mcp` の 127.0.0.1 だけで(OpenSearch はテストの上書きが足したもの)、
そこから Admin API・Search API に届かない。`/healthz` 以外は Bearer が要り、不正な Origin・Host は拒否する。
組み込みの guest が有効でも、`mcp` は匿名で使えない。
"""

import httpx2
import pytest

from support import (
    MCP_ENDPOINT,
    MCP_URL,
    McpUser,
    SyntheticData,
    bearer_headers,
    error_text,
    fetch_anonymous_status_of_search_api,
    generate_api_token,
    published_ports,
)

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
def test_the_published_port_does_not_reach_the_api(path: str, user: McpUser) -> None:
    # `httpx2` は `..` を畳むので、生のパスのまま送る。
    url = httpx2.URL(MCP_URL).copy_with(raw_path=path.encode())

    response = httpx2.get(url, headers=bearer_headers(user.token), trust_env=False)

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
    headers: dict[str, str], status: int, user: McpUser
) -> None:
    response = httpx2.post(
        MCP_ENDPOINT,
        json=LIST_TOOLS_REQUEST,
        headers=ACCEPT | bearer_headers(user.token) | headers,
        trust_env=False,
    )

    assert response.status_code == status


@pytest.mark.parametrize("path", ["/mcp", "/mcp/", "/", "/unknown", "/healthz/"])
@pytest.mark.parametrize(
    "headers",
    [{}, {"Authorization": "Basic YWRtaW46YWRtaW4="}, {"Authorization": "Bearer short"}],
    ids=["none", "basic", "malformed"],
)
def test_every_path_but_healthz_requires_a_bearer_token(path: str, headers: dict[str, str]) -> None:
    response = httpx2.post(
        f"{MCP_URL}{path}", json=LIST_TOOLS_REQUEST, headers=ACCEPT | headers, trust_env=False
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_an_enabled_guest_does_not_open_mcp_to_anonymous_clients(
    synthetic_data: SyntheticData, user: McpUser
) -> None:
    synthetic_data.enable_guest()
    # `api` の側では、資格情報なしの検索が通る状態になっている。
    assert fetch_anonymous_status_of_search_api() == 200

    response = httpx2.post(MCP_ENDPOINT, json=LIST_TOOLS_REQUEST, headers=ACCEPT, trust_env=False)

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_healthz_needs_no_token() -> None:
    assert httpx2.get(f"{MCP_URL}/healthz", trust_env=False).status_code == 200


def test_a_token_that_is_not_issued_gets_a_tool_error(user: McpUser) -> None:
    result = McpUser(generate_api_token()).call_tool("list_sources")

    assert result.is_error is True
    assert "The credential is missing, expired, or revoked." in error_text(result)
