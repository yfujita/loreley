"""MCP Server への接続と、Tool の定義の取得・実行(CAA 5.5)。"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.server.mcpserver import MCPServer
from mcp.types import TextContent

logger = logging.getLogger(__name__)

# この版の要求だけが、切断したときに `mcp` 側の Tool も取り消される。
PROTOCOL_VERSION = "2026-07-28"
CONNECT_TIMEOUT_SECONDS = 3.0
# `mcp` の Tool の期限(40 秒)より長くする(CAA 4.2)。
IDLE_TIMEOUT_SECONDS = 60.0


class McpFailureError(Exception):
    """接続、HTTP、期限、MCP の形式の異常。Tool がエラーを返したことは含まない。"""


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass(frozen=True)
class ToolResult:
    """成功なら `content`、Tool がエラーを返したなら `error_message` を持つ。"""

    content: dict[str, Any] | None = None
    error_message: str | None = None


class McpSession:
    def __init__(self, client: Client) -> None:
        self._client = client

    async def list_tools(self) -> list[ToolDefinition]:
        try:
            listed = await self._client.list_tools()
        except Exception as error:
            raise McpFailureError("tools/list failed") from error
        return [
            ToolDefinition(tool.name, tool.description or "", tool.input_schema)
            for tool in listed.tools
        ]

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        try:
            result = await self._client.call_tool(name, arguments)
        except Exception as error:
            raise McpFailureError("tools/call failed") from error
        if result.is_error:
            texts = [block.text for block in result.content if isinstance(block, TextContent)]
            return ToolResult(error_message="\n".join(texts))
        if not isinstance(result.structured_content, dict):
            raise McpFailureError("the tool result has no structured content")
        return ToolResult(content=result.structured_content)


@asynccontextmanager
async def open_mcp_session(
    url: str, *, access_token: str, in_memory_server: MCPServer | None = None
) -> AsyncIterator[McpSession]:
    """質問ごとに開いて閉じる。`in_memory_server` はテストの差し替え用。

    `access_token` は質問した利用者のもの(guest なら代理資格情報)で、この接続にだけ付ける
    (認証・認可設計書 13.3)。

    SDK の内部のタスクグループは、本体の例外も `ExceptionGroup` に包むので、本体の例外は
    ここで取り出してそのまま送出し直す。接続と切断の失敗は `McpFailureError` にする。
    """
    body_error: Exception | None = None
    is_body_complete = False
    try:
        async with httpx2.AsyncClient(
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=httpx2.Timeout(IDLE_TIMEOUT_SECONDS, connect=CONNECT_TIMEOUT_SECONDS),
            # 内部ネットワークの通信なので、環境変数のプロキシを経由させない。
            trust_env=False,
            follow_redirects=False,
        ) as http:
            server = in_memory_server or streamable_http_client(url, http_client=http)
            async with Client(server, mode=PROTOCOL_VERSION) as client:
                try:
                    yield McpSession(client)
                    is_body_complete = True
                except Exception as error:
                    body_error = error
    except Exception as error:
        # 本体が終わっていれば結果はそろっているので、後始末の失敗で回答を捨てない。
        if body_error is None and not is_body_complete:
            raise McpFailureError("the MCP connection failed") from error
        logger.warning("closing the MCP connection failed", exc_info=error)
    if body_error is not None:
        raise body_error
    if not is_body_complete:
        # 接続の失敗で本体が取り消されたのに、例外が送出されなかった場合。
        raise McpFailureError("the MCP connection was closed")
