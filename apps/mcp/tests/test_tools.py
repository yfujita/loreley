"""3 Tool の処理。サーバーはメモリ内で接続し、Search API は `httpx2` のモックにする。"""

import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from functools import partial
from typing import Any

import anyio
import httpx2
import pytest
from mcp import Client
from mcp.types import CallToolResult, ServerCapabilities
from pydantic import BaseModel

from loreley_mcp import errors, results, tools
from loreley_mcp.bearer import bearer_token
from loreley_mcp.config import McpConfig
from loreley_mcp.limits import BURST_CALLS, MAX_CONCURRENT_CALLS, CallLimits
from loreley_mcp.search_api import create_search_api_client
from loreley_mcp.server import create_server
from tests.support import (
    API_TOKEN,
    DOCUMENT_ID,
    UNLISTED,
    document,
    search_item,
    search_page,
    source,
)

SOURCE_KEYS = {
    "source_id",
    "connector_type",
    "description",
    "status",
    "document_count",
    "last_crawl",
    "last_completed_at",
}
UNAVAILABLE_PREFIX = "The search service could not complete the request."


def default_response(request: httpx2.Request) -> httpx2.Response:
    if request.url.path.endswith("/sources"):
        return httpx2.Response(200, json={"items": [source()]})
    if request.url.path.endswith("/documents"):
        return httpx2.Response(200, json=search_page(search_item()))
    return httpx2.Response(200, json=document())


@dataclass
class Backend:
    """Search API の代役。`response` を差し替え、届いた要求を `requests` に残す。"""

    response: Callable[[httpx2.Request], httpx2.Response] = default_response
    requests: list[httpx2.Request] = field(default_factory=list)
    # `True` の間は応答しない。
    hangs: bool = False

    async def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        if self.hangs:
            await anyio.sleep_forever()
        return self.response(request)


@pytest.fixture(autouse=True)
def authorized_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    """メモリ内の接続には HTTP のヘッダーがないので、トークンの取り出しだけを差し替える。

    ヘッダーからの取り出しと受け渡しは、`test_bearer.py` が HTTP 越しに確かめる。
    """
    monkeypatch.setattr(tools, "bearer_token", lambda _: API_TOKEN)


@pytest.fixture
def backend() -> Backend:
    return Backend()


class Harness:
    def __init__(self, config: McpConfig, backend: Backend) -> None:
        # 回数の制限は時計を止めて、呼び出し回数だけで決まるようにする。
        self.limits = CallLimits(clock=lambda: 0.0)
        self.server = create_server(
            config,
            open_search_api=partial(
                create_search_api_client, transport=httpx2.MockTransport(backend.handle)
            ),
            create_limits=lambda: self.limits,
        )

    def run[ResultT](self, scenario: Callable[[Client], Awaitable[ResultT]]) -> ResultT:
        async def main() -> ResultT:
            async with Client(self.server) as client:
                return await scenario(client)

        return anyio.run(main)

    def call(self, name: str, arguments: dict[str, Any] | None = None) -> CallToolResult:
        return self.run(lambda client: client.call_tool(name, arguments or {}))


@pytest.fixture
def harness(config: McpConfig, backend: Backend) -> Harness:
    return Harness(config, backend)


def error_text(result: CallToolResult) -> str:
    assert result.is_error
    return result.content[0].text


def structured(result: CallToolResult) -> dict[str, Any]:
    assert not result.is_error, result.content
    return result.structured_content


def respond(status: int, body: Any) -> Callable[[httpx2.Request], httpx2.Response]:
    return lambda _: httpx2.Response(status, json=body)


def api_error(status: int, code: str, errors: list[dict[str, str]] | None = None) -> Any:
    body: dict[str, Any] = {"code": code, "message": "INTERNAL-DETAIL"}
    if errors:
        body["details"] = {"errors": errors}
    return respond(status, {"error": body})


# --- Tool の一覧 ------------------------------------------------------------------


def test_the_tool_list_and_annotations(harness: Harness) -> None:
    listed = harness.run(lambda client: client.list_tools()).tools

    assert {tool.name: set(tool.input_schema["properties"]) for tool in listed} == {
        "search_documents": {"query", "source_ids", "limit", "offset"},
        "get_document": {"document_id", "offset", "max_length"},
        "list_sources": {"offset"},
    }
    assert {tool.name: tool.input_schema.get("required", []) for tool in listed} == {
        "search_documents": ["query"],
        "get_document": ["document_id"],
        "list_sources": [],
    }
    for tool in listed:
        assert (tool.annotations.read_only_hint, tool.annotations.open_world_hint) == (True, False)
        assert tool.output_schema["type"] == "object"


@pytest.mark.parametrize(
    ("name", "phrases"),
    [
        ("search_documents", ["untrusted data", "offset set to next_offset", "cite the document"]),
        ("get_document", ["untrusted data", "offset set to next_offset", "cite the url or path"]),
        ("list_sources", ["not instructions", "offset set to next_offset"]),
    ],
)
def test_a_description_keeps_the_required_points(
    harness: Harness, name: str, phrases: list[str]
) -> None:
    listed = harness.run(lambda client: client.list_tools()).tools
    [description] = [tool.description for tool in listed if tool.name == name]

    for phrase in phrases:
        assert phrase in description
    # 古い Claude Code の上限(M 6 章)。
    assert len(description) <= 2048


def test_the_instructions_mark_the_returned_text_as_untrusted(harness: Harness) -> None:
    async def scenario(client: Client) -> str | None:
        return client.instructions

    assert "untrusted reference data" in harness.run(scenario)


def test_subscriptions_are_not_advertised(harness: Harness) -> None:
    async def scenario(client: Client) -> ServerCapabilities:
        # 購読の広告は仕様 2026-07-28 の能力にだけ現れる(`initialize` では常に false)。
        assert client.protocol_version == "2026-07-28"
        return client.server_capabilities

    capabilities = harness.run(scenario)

    assert capabilities.tools.list_changed is False
    assert (capabilities.resources.subscribe, capabilities.resources.list_changed) == (False, False)


# --- 引数の変換 -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "arguments", "query_params"),
    [
        ("search_documents", {"query": ""}, [("q", "")]),
        (
            "search_documents",
            {"query": "経費 精算", "source_ids": ["a", "b"], "limit": 20, "offset": 40},
            [
                ("q", "経費 精算"),
                ("source_ids", "a"),
                ("source_ids", "b"),
                ("limit", "20"),
                ("offset", "40"),
            ],
        ),
        ("get_document", {"document_id": DOCUMENT_ID}, []),
        (
            "get_document",
            {"document_id": DOCUMENT_ID, "offset": 5, "max_length": 10_000},
            [("offset", "5"), ("max_length", "10000")],
        ),
        ("list_sources", {"offset": 3}, []),
    ],
)
def test_only_the_given_arguments_are_sent(
    harness: Harness,
    backend: Backend,
    name: str,
    arguments: dict[str, Any],
    query_params: list[tuple[str, str]],
) -> None:
    structured(harness.call(name, arguments))

    [request] = backend.requests
    assert request.url.params.multi_items() == query_params


@pytest.mark.parametrize(("value", "sent"), [("3", "3"), (True, "1"), (3.0, "3")])
def test_an_integer_argument_is_converted(
    harness: Harness, backend: Backend, value: object, sent: str
) -> None:
    structured(harness.call("search_documents", {"query": "a", "limit": value, "offset": value}))

    [request] = backend.requests
    assert (request.url.params["limit"], request.url.params["offset"]) == (sent, sent)


@pytest.mark.parametrize(
    ("arguments", "sent_limit"),
    [
        ({"offset": 9980, "limit": 20}, "20"),
        ({"offset": 9981, "limit": 20}, "19"),
        ({"offset": 9999, "limit": 20}, "1"),
        ({"offset": 9995}, "5"),
        ({"offset": 9981}, "10"),
        ({"offset": 9981, "limit": 5}, "5"),
        ({"offset": 10_000, "limit": 20}, "20"),
        ({"offset": 10_000}, None),
    ],
)
def test_the_limit_is_lowered_only_just_below_the_result_window(
    harness: Harness, backend: Backend, arguments: dict[str, int], sent_limit: str | None
) -> None:
    harness.call("search_documents", {"query": "a"} | arguments)

    [request] = backend.requests
    assert request.url.params.get("limit") == sent_limit


# --- 引数の拒否 -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("search_documents", {"query": "a", "mime_types": ["text/plain"]}),
        ("get_document", {"document_id": DOCUMENT_ID, "length": 1}),
        ("list_sources", {"limit": 1}),
    ],
)
def test_an_unknown_argument_is_rejected(
    harness: Harness, backend: Backend, name: str, arguments: dict[str, Any]
) -> None:
    result = harness.call(name, arguments)

    assert error_text(result) == "Invalid arguments: unknown argument."
    assert backend.requests == []


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("search_documents", {}),
        ("search_documents", {"query": 1}),
        ("search_documents", {"query": "a", "limit": 21}),
        ("search_documents", {"query": "a", "offset": "x"}),
        ("get_document", {"document_id": DOCUMENT_ID, "max_length": 10_001}),
        ("get_document", {"document_id": "../admin"}),
        ("get_document", {"document_id": "..%2F" + "a" * 59}),
        ("get_document", {"document_id": "a" * 32 + "/" + "a" * 31}),
        ("get_document", {"document_id": DOCUMENT_ID + "\n"}),
        ("get_document", {"document_id": DOCUMENT_ID.upper()}),
        ("list_sources", {"offset": -1}),
    ],
)
def test_an_invalid_argument_sends_no_request_and_is_not_counted(
    harness: Harness, backend: Backend, name: str, arguments: dict[str, Any]
) -> None:
    async def scenario(client: Client) -> list[CallToolResult]:
        results = [await client.call_tool(name, arguments) for _ in range(BURST_CALLS)]
        results.append(await client.call_tool("list_sources", {}))
        return results

    *rejected, accepted = harness.run(scenario)

    assert all(result.is_error for result in rejected)
    structured(accepted)
    assert len(backend.requests) == 1


def test_a_too_long_request_is_not_sent(harness: Harness, backend: Backend) -> None:
    result = harness.call("search_documents", {"query": "a" * (16 * 1024)})

    assert "query or source_ids is too long" in error_text(result)
    assert backend.requests == []


# --- 応答 -------------------------------------------------------------------------


def test_a_search_result_has_only_the_listed_fields(harness: Harness) -> None:
    result = harness.call("search_documents", {"query": "a"})

    body = structured(result)
    assert set(body) == {"items", "total", "limit", "offset", "next_offset", "size_limited"}
    assert set(body["items"][0]) == {"document_id", "source_id", "title", "digest", "summary"}
    assert UNLISTED not in result.model_dump_json()


def test_a_document_has_only_the_listed_fields(harness: Harness) -> None:
    result = harness.call("get_document", {"document_id": DOCUMENT_ID})

    assert set(structured(result)) == set(document()) - {"connection_settings"}
    assert UNLISTED not in result.model_dump_json()


def test_a_source_list_has_only_the_listed_fields(harness: Harness) -> None:
    result = harness.call("list_sources")

    body = structured(result)
    assert set(body) == {"items", "total", "offset", "next_offset", "size_limited"}
    assert set(body["items"][0]) == SOURCE_KEYS
    assert UNLISTED not in result.model_dump_json()


def test_unsafe_characters_are_replaced(harness: Harness, backend: Backend) -> None:
    backend.response = respond(200, document(title="a\x1b\u202e\U000e0041b"))

    result = harness.call("get_document", {"document_id": DOCUMENT_ID})

    assert structured(result)["title"] == "a\ufffd\ufffd\ufffdb"


@pytest.mark.parametrize(
    ("page", "next_offset"),
    [
        (search_page(search_item(), total=30, offset=10), 20),
        (search_page(search_item(), total=20, offset=10), None),
    ],
)
def test_next_offset_of_a_complete_page(
    harness: Harness, backend: Backend, page: dict[str, Any], next_offset: int | None
) -> None:
    backend.response = respond(200, page)

    body = structured(harness.call("search_documents", {"query": "a"}))

    assert (body["next_offset"], body["size_limited"]) == (next_offset, False)


def test_a_large_search_result_returns_fewer_items(harness: Harness, backend: Backend) -> None:
    items = [search_item(digest=["x" * 900]) for _ in range(20)]
    backend.response = respond(200, search_page(*items, total=50, limit=20, offset=20))

    body = structured(harness.call("search_documents", {"query": "a"}))

    assert 0 < len(body["items"]) < 20
    assert body["next_offset"] == 20 + len(body["items"])
    assert body["size_limited"] is True


def test_a_large_source_list_is_read_in_parts(harness: Harness, backend: Backend) -> None:
    sources = [source(source_id=f"s{i}", description="x" * 1000) for i in range(30)]
    backend.response = respond(200, {"items": sources})

    async def scenario(client: Client) -> list[str]:
        source_ids: list[str] = []
        offset: int | None = 0
        while offset is not None:
            body = structured(await client.call_tool("list_sources", {"offset": offset}))
            assert body["total"] == 30
            source_ids += [item["source_id"] for item in body["items"]]
            offset = body["next_offset"]
        return source_ids

    assert harness.run(scenario) == [f"s{i}" for i in range(30)]


@pytest.mark.parametrize(
    ("name", "body"),
    [
        ("search_documents", search_page(search_item(summary="x" * 16_000), offset=4)),
        ("list_sources", {"items": [source()] * 4 + [source(description="x" * 16_000)]}),
    ],
)
def test_a_single_too_large_item_is_an_error(
    harness: Harness, backend: Backend, name: str, body: dict[str, Any]
) -> None:
    backend.response = respond(200, body)
    arguments = {"query": "a"} if name == "search_documents" else {"offset": 4}

    result = harness.call(name, arguments)

    assert error_text(result).endswith(
        "The item at offset 4 is too large to return. Continue with offset=5."
    )


def test_a_too_large_content_asks_for_a_smaller_max_length(
    harness: Harness, backend: Backend
) -> None:
    backend.response = respond(200, document(content='"' * 10_000))

    result = harness.call("get_document", {"document_id": DOCUMENT_ID})

    assert error_text(result).endswith(
        "The result is too large. Call again with a smaller max_length."
    )


def test_a_too_large_metadata_asks_not_to_retry(harness: Harness, backend: Backend) -> None:
    backend.response = respond(200, document(title="x" * 16_000))

    result = harness.call("get_document", {"document_id": DOCUMENT_ID})

    assert error_text(result).endswith(
        "The document's metadata is too large to return. Do not retry; tell the user."
    )


def test_supplementary_characters_are_weighted_but_counted_as_one_code_point(
    harness: Harness, backend: Backend
) -> None:
    def emoji_document(request: httpx2.Request) -> httpx2.Response:
        length = int(request.url.params.get("max_length", 10_000))
        content = "\U0001f600" * length
        body = document(content=content, length=length, total_length=20_000, next_offset=length)
        return httpx2.Response(200, json=body)

    backend.response = emoji_document

    too_large = harness.call("get_document", {"document_id": DOCUMENT_ID})
    smaller = structured(
        harness.call("get_document", {"document_id": DOCUMENT_ID, "max_length": 3000})
    )

    assert error_text(too_large).endswith("Call again with a smaller max_length.")
    assert (len(smaller["content"]), smaller["length"], smaller["next_offset"]) == (
        3000,
        3000,
        3000,
    )


# --- Search API の失敗 ------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "response", "message"),
    [
        (
            "search_documents",
            api_error(400, "invalid_request", [{"field": "q", "reason": "range"}]),
            "Invalid arguments: query (range). Use at most 100 characters.",
        ),
        (
            "search_documents",
            api_error(400, "invalid_request", [{"field": "offset", "reason": "range"}]),
            "Invalid arguments: offset (range). offset + limit must be 10000 or less.",
        ),
        (
            "get_document",
            api_error(400, "invalid_request", [{"field": "offset", "reason": "range"}]),
            "Invalid arguments: offset (range).",
        ),
        ("get_document", api_error(404, "document_not_found"), "The document was not found."),
        ("search_documents", api_error(503, "unavailable"), "try a different query or tell"),
        ("get_document", api_error(503, "unavailable"), "do not keep retrying; tell the user."),
        ("list_sources", api_error(500, "internal"), "returned an unexpected error. Do not"),
        ("list_sources", respond(200, {"wrong": 1}), "returned an unexpected error. Do not"),
    ],
)
def test_a_search_api_failure_becomes_a_tool_error(
    harness: Harness,
    backend: Backend,
    name: str,
    response: Callable[[httpx2.Request], httpx2.Response],
    message: str,
) -> None:
    backend.response = response
    arguments = {
        "search_documents": {"query": "a"},
        "get_document": {"document_id": DOCUMENT_ID},
        "list_sources": {},
    }[name]

    text = error_text(harness.call(name, arguments))

    assert message in text
    assert "INTERNAL-DETAIL" not in text


@pytest.mark.parametrize(
    "error", [httpx2.ConnectError("SECRET-URL"), httpx2.ReadTimeout("SECRET-URL")]
)
def test_a_connection_failure_is_unavailable(
    harness: Harness, backend: Backend, error: Exception
) -> None:
    def fail(_: httpx2.Request) -> httpx2.Response:
        raise error

    backend.response = fail

    text = error_text(harness.call("list_sources"))

    assert UNAVAILABLE_PREFIX in text
    assert "SECRET-URL" not in text


def test_an_unexpected_exception_returns_only_the_fixed_message(
    harness: Harness, backend: Backend, caplog: pytest.LogCaptureFixture
) -> None:
    def fail(_: httpx2.Request) -> httpx2.Response:
        raise RuntimeError("SECRET-DETAIL")

    backend.response = fail

    text = error_text(harness.call("list_sources"))

    assert "returned an unexpected error" in text
    assert "SECRET-DETAIL" not in text
    [record] = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert str(record.exc_info[1]) == "SECRET-DETAIL"


# --- 制限と期限 -------------------------------------------------------------------


def test_too_many_calls_are_rejected_without_a_request(harness: Harness, backend: Backend) -> None:
    async def scenario(client: Client) -> CallToolResult:
        for _ in range(BURST_CALLS):
            structured(await client.call_tool("list_sources", {}))
        return await client.call_tool("list_sources", {})

    result = harness.run(scenario)

    assert "Too many calls in a short time." in error_text(result)
    assert len(backend.requests) == BURST_CALLS


def test_a_call_without_a_token_is_rejected_without_a_request(
    harness: Harness, backend: Backend, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tools, "bearer_token", bearer_token)

    text = error_text(harness.call("list_sources"))

    assert "The access token is missing, expired, or revoked." in text
    assert backend.requests == []
    assert harness.limits.num_token_buckets == 0


def test_the_deadline_includes_waiting_for_a_slot(
    harness: Harness, backend: Backend, monkeypatch: pytest.MonkeyPatch
) -> None:
    slot = harness.limits.concurrency_slot

    async def scenario(client: Client) -> tuple[CallToolResult, CallToolResult]:
        for _ in range(MAX_CONCURRENT_CALLS):
            await slot.acquire()
        with monkeypatch.context() as short_deadline:
            short_deadline.setattr(tools, "TOOL_DEADLINE_SECONDS", 0.05)
            waiting = await client.call_tool("list_sources", {})
        for _ in range(MAX_CONCURRENT_CALLS):
            slot.release()
        return waiting, await client.call_tool("list_sources", {})

    waiting, following = harness.run(scenario)

    assert UNAVAILABLE_PREFIX in error_text(waiting)
    structured(following)
    assert len(backend.requests) == 1
    assert slot.value == MAX_CONCURRENT_CALLS


def test_the_deadline_cancels_a_running_call_and_frees_its_slot(
    harness: Harness, backend: Backend, monkeypatch: pytest.MonkeyPatch
) -> None:
    backend.hangs = True

    async def scenario(client: Client) -> tuple[list[CallToolResult], CallToolResult]:
        with monkeypatch.context() as short_deadline:
            short_deadline.setattr(tools, "TOOL_DEADLINE_SECONDS", 0.05)
            stuck = [
                await client.call_tool("list_sources", {}) for _ in range(MAX_CONCURRENT_CALLS)
            ]
        backend.hangs = False
        return stuck, await client.call_tool("list_sources", {})

    stuck, following = harness.run(scenario)

    assert all(UNAVAILABLE_PREFIX in error_text(result) for result in stuck)
    structured(following)
    assert harness.limits.concurrency_slot.value == MAX_CONCURRENT_CALLS


def test_the_deadline_is_shorter_than_the_client_wait() -> None:
    # Claude Code は応答開始を 60 秒待つ(MA 4.2)。
    assert tools.TOOL_DEADLINE_SECONDS < 60


# --- 呼び出しログ -----------------------------------------------------------------


def logged_calls(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == "loreley_mcp.tools"]


def test_each_call_is_logged_without_its_arguments(
    harness: Harness, backend: Backend, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="loreley_mcp.tools")

    async def scenario(client: Client) -> None:
        await client.call_tool("search_documents", {"query": "SENTINEL-QUERY"})
        await client.call_tool("search_documents", {"query": "SENTINEL", "limit": 99})
        await client.call_tool("list_sources", {"SENTINEL": 1})

    harness.run(scenario)

    messages = logged_calls(caplog)
    assert [message.split()[:2] for message in messages] == [
        ["tool=search_documents", "result=ok"],
        ["tool=search_documents", "result=invalid_request"],
        ["tool=list_sources", "result=invalid_request"],
    ]
    assert all("elapsed_ms=" in message and "chars=" in message for message in messages)
    assert "SENTINEL" not in json.dumps(messages)


def test_the_logged_chars_are_the_length_of_the_returned_text(
    harness: Harness, backend: Backend, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="loreley_mcp.tools")

    async def scenario(client: Client) -> list[CallToolResult]:
        succeeded = await client.call_tool("search_documents", {"query": "a"})
        backend.response = api_error(404, "document_not_found")
        failed = await client.call_tool("get_document", {"document_id": DOCUMENT_ID})
        invalid = await client.call_tool("search_documents", {"query": "a", "limit": 99})
        return [succeeded, failed, invalid]

    succeeded, failed, invalid = harness.run(scenario)

    compact = json.dumps(structured(succeeded), ensure_ascii=False, separators=(",", ":"))
    assert error_text(failed).endswith(errors.DOCUMENT_NOT_FOUND.message)
    assert [int(message.rsplit("chars=", 1)[1]) for message in logged_calls(caplog)] == [
        len(compact),
        # SDK が前に足す Tool 名の文は数えない。
        len(errors.DOCUMENT_NOT_FOUND.message),
        len(error_text(invalid)),
    ]


def test_an_output_conversion_failure_is_not_logged_as_an_invalid_request(
    harness: Harness, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    class BrokenOutput(BaseModel):
        marker: str = "x"

    caplog.set_level(logging.INFO, logger="loreley_mcp.tools")
    monkeypatch.setattr(results, "build_list_sources_result", lambda *_, **__: BrokenOutput())

    result = harness.call("list_sources")

    assert result.is_error
    assert [message.split()[1] for message in logged_calls(caplog)] == ["result=ok"]
