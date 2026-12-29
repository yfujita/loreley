import json
import threading
from collections.abc import Awaitable, Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import anyio
import httpx2
import pytest

from loreley_mcp.search_api import (
    FailureKind,
    FieldError,
    SearchApiClient,
    SearchApiError,
    create_search_api_client,
)
from tests.support import API_TOKEN, SESSION_TOKEN

BASE_URL = "http://search-api.invalid:8080"
TOKEN = API_TOKEN
DOCUMENT_ID = "0123456789abcdef" * 4
SEARCH_BODY = {"items": [], "total": 0, "limit": 10, "offset": 0}
DOCUMENT_BODY = {
    "document_id": DOCUMENT_ID,
    "source_id": "handbook",
    "title": "手引き",
    "url": None,
    "path": "a.md",
    "index_status": "indexed",
    "content": "本文",
    "offset": 0,
    "length": 2,
    "total_length": 2,
    "next_offset": None,
    "truncated": False,
}


Handler = Callable[[httpx2.Request], httpx2.Response]


def run_with_client(
    handler: Handler, call: Callable[[SearchApiClient], Awaitable[object]]
) -> tuple[object, list[httpx2.Request]]:
    requests: list[httpx2.Request] = []

    def record(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return handler(request)

    async def main() -> object:
        transport = httpx2.MockTransport(record)
        async with create_search_api_client(BASE_URL, transport=transport) as client:
            return await call(client)

    return anyio.run(main), requests


def respond(status: int, body: Any = None, **options: Any) -> Handler:
    if body is not None:
        options["content"] = json.dumps(body)
    return lambda _: httpx2.Response(status, **options)


def failure_of(
    handler: Handler,
    call: Callable[[SearchApiClient], Awaitable[object]] = lambda c: c.list_sources(TOKEN),
) -> SearchApiError:
    with pytest.raises(SearchApiError) as raised:
        run_with_client(handler, call)
    return raised.value


def test_search_sends_every_given_argument() -> None:
    _, [request] = run_with_client(
        respond(200, SEARCH_BODY),
        lambda c: c.search_documents(
            TOKEN, query="経費 精算", source_ids=["a", "b"], limit=5, offset=20
        ),
    )

    assert request.method == "GET"
    assert request.url.path == "/api/search/v1/documents"
    assert request.url.params.multi_items() == [
        ("q", "経費 精算"),
        ("source_ids", "a"),
        ("source_ids", "b"),
        ("limit", "5"),
        ("offset", "20"),
    ]


def test_search_does_not_send_omitted_arguments() -> None:
    _, [request] = run_with_client(
        respond(200, SEARCH_BODY), lambda c: c.search_documents(TOKEN, query="")
    )

    assert request.url.params.multi_items() == [("q", "")]


@pytest.mark.parametrize(
    ("arguments", "expected_path"),
    [
        ({}, f"/api/search/v1/documents/{DOCUMENT_ID}"),
        (
            {"offset": 0, "max_length": 100},
            f"/api/search/v1/documents/{DOCUMENT_ID}?offset=0&max_length=100",
        ),
    ],
)
def test_fetch_document_path(arguments: dict[str, int], expected_path: str) -> None:
    document, [request] = run_with_client(
        respond(200, DOCUMENT_BODY), lambda c: c.fetch_document(TOKEN, DOCUMENT_ID, **arguments)
    )

    assert request.url.raw_path.decode() == expected_path
    assert document.content == "本文"


def test_the_token_is_sent_only_with_the_request_it_was_given_for() -> None:
    async def call(client: SearchApiClient) -> None:
        await client.list_sources(API_TOKEN)
        await client.list_sources(SESSION_TOKEN)

    _, requests = run_with_client(respond(200, {"items": []}), call)

    assert [request.headers["authorization"] for request in requests] == [
        f"Bearer {API_TOKEN}",
        f"Bearer {SESSION_TOKEN}",
    ]


def test_list_sources_path() -> None:
    _, [request] = run_with_client(respond(200, {"items": []}), lambda c: c.list_sources(TOKEN))

    assert request.url.raw_path == b"/api/search/v1/sources"


@pytest.mark.parametrize(
    "document_id",
    [
        "..",
        "../../admin/sources",
        "%2F",
        "/",
        f"{DOCUMENT_ID[:-3]}%2F",
        f"{DOCUMENT_ID[:-2]}..",
        f"{DOCUMENT_ID}/",
        f"{DOCUMENT_ID}\n",
        DOCUMENT_ID.upper(),
        "",
    ],
)
def test_an_invalid_document_id_sends_no_request(document_id: str) -> None:
    requests: list[httpx2.Request] = []

    def record(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200)

    with pytest.raises(ValueError):
        run_with_client(record, lambda c: c.fetch_document(TOKEN, document_id))

    assert requests == []


# `q=` を含めたパスは `/api/search/v1/documents?q=` の 27 バイト。
@pytest.mark.parametrize(
    ("num_chars", "is_sent"),
    [(16 * 1024 - 27, True), (16 * 1024 - 26, False), (100_000, False)],
)
def test_a_request_over_16_kib_is_not_sent(num_chars: int, is_sent: bool) -> None:
    requests: list[httpx2.Request] = []

    def record(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200, content=json.dumps(SEARCH_BODY))

    async def call(client: SearchApiClient) -> None:
        await client.search_documents(TOKEN, query="a" * num_chars)

    if is_sent:
        run_with_client(record, call)
        assert len(requests[0].url.raw_path) == 16 * 1024
    else:
        assert failure_of(record, call).kind is FailureKind.REQUEST_TOO_LONG
        assert requests == []


def test_a_redirect_is_not_followed() -> None:
    requests: list[httpx2.Request] = []

    def redirect(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(307, headers={"location": "/api/admin/v1/sources"})

    error = failure_of(redirect)

    assert (error.kind, error.status) == (FailureKind.UNEXPECTED, 307)
    assert len(requests) == 1


@pytest.fixture
def proxy_url() -> Iterator[str]:
    """使われたら 200 の正しい応答を返すプロキシ。"""

    class Proxy(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            body = b'{"items": []}'
            self.send_response(200)
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Proxy)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    thread.join()
    server.server_close()


def test_the_environment_proxy_is_not_used(monkeypatch: pytest.MonkeyPatch, proxy_url: str) -> None:
    for name in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.setenv(name, proxy_url)
    for name in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(name, raising=False)

    async def main() -> None:
        async with create_search_api_client(BASE_URL) as client:
            await client.list_sources(TOKEN)

    with pytest.raises(SearchApiError) as raised:
        anyio.run(main)

    assert raised.value.kind is FailureKind.UNAVAILABLE


def error_body(code: str, **extra: Any) -> dict[str, Any]:
    return {"error": {"code": code, "message": "m", "retryable": False, **extra}}


def test_400_keeps_the_field_errors() -> None:
    details = {"errors": [{"field": "q", "reason": "range"}]}

    error = failure_of(respond(400, error_body("invalid_request", details=details)))

    assert (error.kind, error.status) == (FailureKind.INVALID_REQUEST, 400)
    assert error.field_errors == (FieldError(field="q", reason="range"),)


@pytest.mark.parametrize(
    ("status", "body", "kind"),
    [
        (400, error_body("invalid_request"), FailureKind.INVALID_REQUEST),
        (404, error_body("document_not_found"), FailureKind.NOT_FOUND),
        (401, error_body("unauthenticated"), FailureKind.UNAUTHENTICATED),
        (403, error_body("password_change_required"), FailureKind.UNAUTHENTICATED),
        (401, None, FailureKind.UNAUTHENTICATED),
        (404, error_body("not_found"), FailureKind.UNEXPECTED),
        (400, error_body("bad_request"), FailureKind.UNEXPECTED),
        (503, error_body("unavailable"), FailureKind.UNAVAILABLE),
        (503, None, FailureKind.UNAVAILABLE),
        (500, error_body("internal_error"), FailureKind.UNEXPECTED),
        (502, None, FailureKind.UNEXPECTED),
        (405, None, FailureKind.UNEXPECTED),
        (204, None, FailureKind.UNEXPECTED),
    ],
)
def test_classification_by_status(status: int, body: Any, kind: FailureKind) -> None:
    error = failure_of(respond(status, body))

    assert (error.kind, error.status) == (kind, status)
    assert f"status={status}" in str(error)


@pytest.mark.parametrize("status", [200, 400, 404])
@pytest.mark.parametrize("content", [b"<html></html>", b'{"unexpected": 1}', b""])
def test_a_malformed_response_is_unexpected_and_keeps_the_cause(
    status: int, content: bytes
) -> None:
    error = failure_of(respond(status, content=content))

    assert (error.kind, error.status) == (FailureKind.UNEXPECTED, status)
    assert error.__cause__ is not None


@pytest.mark.parametrize(
    ("raised", "kind"),
    [
        (httpx2.ConnectError("refused"), FailureKind.UNAVAILABLE),
        (httpx2.ConnectTimeout("connect timed out"), FailureKind.UNAVAILABLE),
        (httpx2.ReadTimeout("read timed out"), FailureKind.UNAVAILABLE),
        (httpx2.RemoteProtocolError("disconnected"), FailureKind.UNAVAILABLE),
        (httpx2.DecodingError("bad encoding"), FailureKind.UNEXPECTED),
    ],
)
def test_classification_of_a_transport_failure(
    raised: httpx2.RequestError, kind: FailureKind
) -> None:
    def fail(_: httpx2.Request) -> httpx2.Response:
        raise raised

    error = failure_of(fail)

    assert (error.kind, error.status) == (kind, None)
    assert error.__cause__ is raised


def test_timeouts() -> None:
    _, [request] = run_with_client(respond(200, {"items": []}), lambda c: c.list_sources(TOKEN))

    assert request.extensions["timeout"] == {
        "connect": 3.0,
        "read": 35.0,
        "write": 35.0,
        "pool": 35.0,
    }
