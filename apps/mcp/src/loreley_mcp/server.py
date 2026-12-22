"""MCPServer の生成と、Streamable HTTP のアプリの組み立て(MA 3.2・5.1・7.2)。"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse

from loreley_mcp import __version__
from loreley_mcp.config import McpConfig

SERVER_NAME = "loreley"
MCP_PATH = "/mcp"
HEALTH_PATH = "/healthz"
MAX_REQUEST_BODY_BYTES = 1024 * 1024
# ループバックに固定する(設定にしない)。publish 先が 127.0.0.1 だけのため(MA 5.1)。
ALLOWED_HOSTS = ("127.0.0.1:*", "localhost:*", "[::1]:*")


@asynccontextmanager
async def _lifespan(_: MCPServer) -> AsyncIterator[None]:
    """プロセスで 1 回だけ実行される。Search API のクライアントなどの生成と終了はここに置く。"""
    yield


async def _healthz(_: Request) -> PlainTextResponse:
    """何にも接続しない死活確認。MCP の経路ではないので、Host・Origin の検証は掛からない。"""
    return PlainTextResponse("ok")


def create_server() -> MCPServer:
    # `log_level=None`: SDK にログを設定させない(`logging_setup` が設定する)。
    server = MCPServer(
        SERVER_NAME,
        version=__version__,
        log_level=None,
        subscriptions=False,
        lifespan=_lifespan,
    )
    server.custom_route(HEALTH_PATH, methods=["GET"])(_healthz)
    return server


def create_app(config: McpConfig) -> Starlette:
    app = create_server().streamable_http_app(
        streamable_http_path=MCP_PATH,
        stateless_http=True,
        json_response=True,
        json_cancel_on_disconnect=True,
        max_request_body_size=MAX_REQUEST_BODY_BYTES,
        # 必ず明示する。省くと、`0.0.0.0` での待ち受けでは検証が無効になりうる。
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=list(ALLOWED_HOSTS),
            allowed_origins=list(config.allowed_origins),
        ),
    )
    app.router.redirect_slashes = False
    return app
