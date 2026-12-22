"""MCP-V-1〜7 の試作。固定データを返すだけで、Search API にはつながない。本実装に持ち込まない。"""

import json
import logging
import os
import random
from typing import Annotated, Any

import anyio
import uvicorn
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp_types import CallToolResult, TextContent, ToolAnnotations
from pydantic import BaseModel, Field
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send

RESPONSE_MAX_CHARS = 16_000
CONTENT_MAX_CHARS = 10_000
# SDK の記録の観察(V-7)では固定せず、本実装に近い状態を見るときだけ 1 にする。
PINNED_LOGGERS = ("mcp", "sse_starlette", "httpx2", "httpcore2", "uvicorn.access")

logger = logging.getLogger("verify")
READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)


# --- 固定データ -----------------------------------------------------------------

JAPANESE = (
    "経費の精算は、支払日の翌月末までに申請してください。領収書の原本は経理部に提出し、"
    "電子データは社内の文書管理システムに保存します。承認者が不在の場合は代理の承認者を指定できます。"
    "出張旅費の日当は役職と行き先によって異なるため、旅費規程の別表を確認してください。\n"
)
JSON_TEXT = (
    '{"id": 10482, "name": "loreley\\\\config", "tags": ["a", "b"], "enabled": true,\n'
    '  "path": "C:\\\\Users\\\\demo\\\\\\"x\\"", "limits": {"rps": 2.0, "burst": 10}},\n'
)
SOURCE_CODE = (
    'def fetch_rows(conn: "Connection", *, limit: int = 10) -> list[dict[str, str]]:\n'
    '\tquery = "SELECT id, name FROM t WHERE name LIKE \'%\\_%\' LIMIT ?"\n'
    '\treturn [{"id": str(r[0]), "name": r[1]} for r in conn.execute(query, (limit,))]\n\n'
)
LOG_TEXT = (
    "2026-12-23T04:11:09.482Z ERROR [worker-7f3a9c] req=9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d "
    "sha256=e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 "
    "ip=10.42.17.203:51514 code=ECONNRESET latency_ms=30012 xK9_qZ2vLmP7\n"
)


def _random_chars(ranges: list[tuple[int, int]], num_chars: int, seed: int) -> str:
    generator = random.Random(seed)
    pool = [chr(cp) for start, end in ranges for cp in range(start, end + 1)]
    return "".join(generator.choice(pool) for _ in range(num_chars))


EMOJI_RANGES = [(0x1F300, 0x1F5FF), (0x1F600, 0x1F64F), (0x1F900, 0x1F9FF)]
# CJK 拡張 B、楔形文字、ヒエログリフ、数学用英数字(トークンの効率が悪い文字の最悪側)。
RARE_RANGES = [(0x20000, 0x2A6DF), (0x12000, 0x12399), (0x13000, 0x1342E), (0x1D400, 0x1D454)]


def _emoji_mixed(num_chars: int) -> str:
    """日本語の文に絵文字(ZWJ の結合を含む)が混ざる、現実寄りの文書。"""
    emoji = _random_chars(EMOJI_RANGES, num_chars, seed=1)
    pieces = [
        f"本日の作業は完了しました{emoji[i]}{emoji[i + 1]}👨‍👩‍👧‍👦🏳️‍🌈👍🏽\n"
        for i in range(0, num_chars // 10, 2)
    ]
    return "".join(pieces)


def make_text(kind: str, num_chars: int) -> str:
    if kind == "emoji":
        return _random_chars(EMOJI_RANGES, num_chars, seed=2)
    if kind == "rare":
        return _random_chars(RARE_RANGES, num_chars, seed=3)
    if kind == "emoji_mixed":
        base = _emoji_mixed(num_chars * 2)
    else:
        base = {"japanese": JAPANESE, "json": JSON_TEXT, "source": SOURCE_CODE, "logs": LOG_TEXT}[
            kind
        ]
    return (base * (num_chars // len(base) + 1))[:num_chars]


def weighted_chars(text: str) -> int:
    """U+FFFF を超える文字は 1 文字あたりのトークンが多いので 4 と数える(V-6 の見直し)。"""
    return sum(4 if ord(char) > 0xFFFF else 1 for char in text)


def truncate_to_weight(text: str, max_weight: int) -> str:
    total = 0
    for index, char in enumerate(text):
        total += weighted_chars(char)
        if total > max_weight:
            return text[:index]
    return text


def compact_json(model: BaseModel) -> str:
    return json.dumps(model.model_dump(mode="json"), ensure_ascii=False, separators=(",", ":"))


def response_weight(model: BaseModel) -> int:
    return weighted_chars(compact_json(model))


# --- 応答の型 --------------------------------------------------------------------


class SearchItem(BaseModel):
    document_id: str
    source_id: str
    title: str
    digest: list[str]
    summary: str | None


class SearchResult(BaseModel):
    items: list[SearchItem]
    total: int
    limit: int
    offset: int
    next_offset: int | None
    size_limited: bool
    tail_marker: str


class DocumentResult(BaseModel):
    document_id: str
    source_id: str
    title: str
    url: str | None
    path: str | None
    index_status: str
    content: str
    offset: int
    length: int
    total_length: int
    next_offset: int | None
    truncated: bool
    tail_marker: str


class SourceItem(BaseModel):
    source_id: str
    connector_type: str
    description: str
    status: str
    document_count: int
    last_crawl: str | None
    last_completed_at: str | None


class SourceResult(BaseModel):
    items: list[SourceItem]
    total: int
    offset: int
    next_offset: int | None
    size_limited: bool
    tail_marker: str


class BrokenOutput(BaseModel):
    count: int


def _log_size(tool: str, kind: str, result: BaseModel) -> None:
    logger.info(
        "tool=%s kind=%s structured_chars=%d weighted=%d",
        tool,
        kind,
        len(compact_json(result)),
        response_weight(result),
    )


# --- サーバー --------------------------------------------------------------------


class StrictMCPServer(MCPServer):
    """SDK は未知の引数を黙って捨てるので、SDK の検証より前に生の引数名を確かめる。"""

    async def call_tool(
        self, name: str, arguments: dict[str, Any], context: Context | None = None
    ) -> Any:
        for tool in await self.list_tools():
            if tool.name != name:
                continue
            if arguments.keys() - tool.input_schema.get("properties", {}).keys():
                # SDK が INFO で文面をログに出すので、キー名や値は入れない。
                raise ToolError("Invalid arguments: unknown argument.")
        return await super().call_tool(name, arguments, context)


mcp = StrictMCPServer(
    "loreley-verify",
    instructions="Verification server for Loreley. All data is fixed test data.",
    log_level=None,
    subscriptions=False,
)

Kind = str
KINDS = "japanese|json|source|logs|emoji|emoji_mixed|rare"


@mcp.tool(annotations=READ_ONLY)
def search_documents(
    query: str,
    source_ids: list[str] | None = None,
    limit: Annotated[int, Field(le=20)] = 20,
    offset: int = 0,
) -> SearchResult:
    """Search test documents. query selects the kind of text in the results:
    japanese (default for any other query), json, source, logs, emoji, emoji_mixed, rare."""
    kind = query if query in KINDS.split("|") else "japanese"
    items = [
        SearchItem(
            document_id=f"{index:064x}",
            source_id="handbook",
            title=f"経費精算の手引き {index}",
            digest=[make_text(kind, 300) for _ in range(3)],
            summary=None,
        )
        for index in range(limit)
    ]
    result = SearchResult(
        items=items,
        total=137,
        limit=limit,
        offset=offset,
        next_offset=offset + limit,
        size_limited=False,
        tail_marker=f"TAIL-search-{kind}-7Q4",
    )
    while response_weight(result) > RESPONSE_MAX_CHARS:
        result.items.pop()
        result.next_offset = offset + len(result.items)
        result.size_limited = True
    _log_size("search_documents", kind, result)
    return result


@mcp.tool(annotations=READ_ONLY)
def get_document(
    document_id: Annotated[str, Field(pattern=rf"^({KINDS}|[0-9a-f]{{64}})$")],
    offset: int = 0,
    max_length: Annotated[int, Field(ge=1, le=CONTENT_MAX_CHARS)] = CONTENT_MAX_CHARS,
    pad_to_limit: bool = True,
) -> DocumentResult:
    """Read a test document. document_id selects the kind of text:
    japanese, json, source, logs, emoji, emoji_mixed, rare.
    pad_to_limit=true grows the metadata until the whole result is 16000 weighted characters."""
    kind = document_id if document_id in KINDS.split("|") else "japanese"
    content = truncate_to_weight(make_text(kind, max_length), max_length)
    result = DocumentResult(
        document_id=f"{1:064x}",
        source_id="handbook",
        title="検証用の文書",
        url="https://intranet.example.test/docs/1",
        path="docs/1.md",
        index_status="indexed",
        content=content,
        offset=offset,
        length=len(content),
        total_length=50_000,
        next_offset=offset + len(content),
        truncated=False,
        tail_marker=f"TAIL-document-{kind}-7Q4",
    )
    # エスケープで増える文書は、上限に収まる長さまで本文を削る。
    while (excess := response_weight(result) - RESPONSE_MAX_CHARS) > 0:
        # 1 文字の重みは最大 4 なので、超過分の 1/8 ずつ削れば削りすぎない。
        result.content = result.content[: -max(excess // 8, 1)]
        result.length = len(result.content)
        result.next_offset = offset + result.length
    if pad_to_limit:
        padding = make_text(kind, RESPONSE_MAX_CHARS).replace("\n", " ")
        low, high = 0, len(padding)
        while low < high:
            middle = (low + high + 1) // 2
            result.path = "docs/1.md " + padding[:middle]
            if response_weight(result) <= RESPONSE_MAX_CHARS:
                low = middle
            else:
                high = middle - 1
        result.path = "docs/1.md " + padding[:low]
    _log_size("get_document", kind, result)
    return result


@mcp.tool(annotations=READ_ONLY)
def list_sources(
    offset: Annotated[int, Field(ge=0)] = 0,
    description_kind: str = "japanese",
) -> SourceResult:
    """List test data sources with long descriptions (1000 characters each).
    description_kind: japanese, json, source, logs, emoji, emoji_mixed, rare."""
    kind = description_kind if description_kind in KINDS.split("|") else "japanese"
    total = 40
    result = SourceResult(
        items=[],
        total=total,
        offset=offset,
        next_offset=None,
        size_limited=False,
        tail_marker=f"TAIL-sources-{kind}-7Q4",
    )
    for index in range(offset, total):
        result.items.append(
            SourceItem(
                source_id=f"source-{index:02d}",
                connector_type="filesystem",
                description=make_text(kind, 1000),
                status="completed",
                document_count=123,
                last_crawl="2026-12-23T00:00:00Z",
                last_completed_at="2026-12-23T00:00:00Z",
            )
        )
        if response_weight(result) > RESPONSE_MAX_CHARS:
            result.items.pop()
            result.next_offset = offset + len(result.items)
            result.size_limited = True
            break
    _log_size("list_sources", kind, result)
    return result


@mcp.tool(annotations=READ_ONLY)
def probe_markers() -> CallToolResult:
    """Return a test result. Report every marker string you can see in this result."""
    return CallToolResult(
        content=[TextContent(type="text", text="marker: ONLY-IN-CONTENT-KIWI-4821")],
        structured_content={"marker": "ONLY-IN-STRUCTURED-MANGO-9375"},
    )


@mcp.tool(annotations=READ_ONLY)
async def probe_slow(seconds: float = 30) -> str:
    """Sleep for the given seconds, then return (shutdown test)."""
    logger.info("probe_slow started")
    try:
        await anyio.sleep(seconds)
    except anyio.get_cancelled_exc_class():
        logger.info("probe_slow cancelled")
        raise
    return "done"


@mcp.tool(annotations=READ_ONLY)
def probe_broken_output() -> BrokenOutput:
    """Return a value that does not match the declared output type (logging test)."""
    return {"count": "BROKEN-OUTPUT-MARKER-5531"}  # type: ignore[return-value]


@mcp.custom_route("/healthz", methods=["GET"])
async def healthz(_: Request) -> PlainTextResponse:
    return PlainTextResponse("ok")


class RequestHeaderLog:
    """V-2・V-3 用。拒否される要求も見えるように、SDK の検証より外側で記録する。"""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == "/healthz":
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin-1"): v.decode("latin-1") for k, v in scope["headers"]}
        status: list[int] = []

        async def record_status(message: Any) -> None:
            if message["type"] == "http.response.start":
                status.append(message["status"])
            await send(message)

        try:
            await self.app(scope, receive, record_status)
        finally:
            logger.info(
                "request method=%s path=%s host=%r origin=%r protocol_version=%r "
                "mcp_method=%r user_agent=%r status=%s",
                scope["method"],
                scope["path"],
                headers.get("host"),
                headers.get("origin"),
                headers.get("mcp-protocol-version"),
                headers.get("mcp-method"),
                headers.get("user-agent"),
                status[0] if status else None,
            )


def main() -> None:
    logging.basicConfig(
        level=os.environ.get("VERIFY_LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    if os.environ.get("VERIFY_PIN_LOGGERS") == "1":
        for name in PINNED_LOGGERS:
            logging.getLogger(name).setLevel(logging.ERROR)
    app = mcp.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        json_cancel_on_disconnect=True,
        max_request_body_size=1024 * 1024,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=["127.0.0.1:*", "localhost:*", "[::1]:*"],
            allowed_origins=[],
        ),
        host="0.0.0.0",
    )
    app.router.redirect_slashes = False
    uvicorn.run(
        RequestHeaderLog(app),
        host="0.0.0.0",
        port=8003,
        log_config=None,
        access_log=False,
        timeout_graceful_shutdown=10,
    )


if __name__ == "__main__":
    main()
