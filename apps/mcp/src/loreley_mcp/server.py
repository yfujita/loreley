"""MCPServer の生成と、Streamable HTTP のアプリの組み立て(MA 3.2・5.1・7.2)。"""

from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse

from loreley_mcp import __version__, descriptions, tools
from loreley_mcp.bearer import RequireBearerMiddleware
from loreley_mcp.config import McpConfig
from loreley_mcp.limits import CallLimits
from loreley_mcp.search_api import SearchApiClient, create_search_api_client

SERVER_NAME = "loreley"
MCP_PATH = "/mcp"
HEALTH_PATH = "/healthz"
MAX_REQUEST_BODY_BYTES = 1024 * 1024
# ループバックは設定で外せない。publish 先が 127.0.0.1 だけのため(MA 5.1)。
LOOPBACK_HOSTS = ("127.0.0.1:*", "localhost:*", "[::1]:*")


TOOLS = (
    (tools.search_documents, descriptions.SEARCH_DOCUMENTS),
    (tools.get_document, descriptions.GET_DOCUMENT),
    (tools.list_sources, descriptions.LIST_SOURCES),
)
READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)

SearchApiOpener = Callable[[str], AbstractAsyncContextManager[SearchApiClient]]


class LoreleyMCPServer(MCPServer[tools.ToolDependencies]):
    """未知の引数を拒否する。SDK の引数の検証より前に、生の引数名を確かめる(M 2.1)。"""

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any],
        context: Context[tools.ToolDependencies, Any] | None = None,
    ) -> Any:
        call_sdk = super().call_tool
        for tool in await self.list_tools():
            if tool.name == name:
                return await tools.call_checked(
                    name,
                    tool.input_schema["properties"],
                    arguments,
                    lambda: call_sdk(name, arguments, context),
                )
        # 未知の Tool は SDK がエラーにする。
        return await call_sdk(name, arguments, context)


async def _healthz(_: Request) -> PlainTextResponse:
    """何にも接続しない死活確認。Bearer と Host・Origin の検証は掛からない。"""
    return PlainTextResponse("ok")


def create_server(
    config: McpConfig,
    *,
    open_search_api: SearchApiOpener = create_search_api_client,
    create_limits: Callable[[], CallLimits] = CallLimits,
) -> MCPServer:
    """`open_search_api` と `create_limits` は、テストの差し替え用。"""

    @asynccontextmanager
    async def lifespan(_: MCPServer) -> AsyncIterator[tools.ToolDependencies]:
        # プロセスで 1 回だけ実行される。制限の状態と接続は、全呼び出しで共有する。
        async with open_search_api(config.search_api_url) as search_api:
            yield tools.ToolDependencies(search_api=search_api, limits=create_limits())

    # `log_level=None`: SDK にログを設定させない(`logging_setup` が設定する)。
    server = LoreleyMCPServer(
        SERVER_NAME,
        version=__version__,
        instructions=descriptions.INSTRUCTIONS,
        log_level=None,
        subscriptions=False,
        lifespan=lifespan,
    )
    for function, description in TOOLS:
        server.add_tool(function, description=description, annotations=READ_ONLY)
    server.custom_route(HEALTH_PATH, methods=["GET"])(_healthz)
    return server


def create_app(config: McpConfig, **server_options: Any) -> Starlette:
    app = create_server(config, **server_options).streamable_http_app(
        streamable_http_path=MCP_PATH,
        stateless_http=True,
        json_response=True,
        json_cancel_on_disconnect=True,
        max_request_body_size=MAX_REQUEST_BODY_BYTES,
        # 必ず明示する。省くと、`0.0.0.0` での待ち受けでは検証が無効になりうる。
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[*LOOPBACK_HOSTS, *config.allowed_hosts],
            allowed_origins=list(config.allowed_origins),
        ),
    )
    app.router.redirect_slashes = False
    # SDK の Host・Origin の検査より先に掛かる(認証・認可設計書 13.2)。
    app.add_middleware(RequireBearerMiddleware, open_path=HEALTH_PATH)
    return app
