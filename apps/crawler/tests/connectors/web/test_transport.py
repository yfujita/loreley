"""`transport` の結合テスト(Web 設計書 13.2)。127.0.0.1 のサーバに HTTP で接続する。"""

import contextlib
import gzip
import logging
import os
import socket
import time
import tracemalloc
import zlib
from ipaddress import ip_network

import pytest
from urllib3.response import GzipDecoder

from loreley_crawler.connectors.interface import ConnectorInterrupted
from loreley_crawler.connectors.web import transport as transport_module
from loreley_crawler.connectors.web.address_guard import PendingDnsThreads, WebNet
from loreley_crawler.connectors.web.deadline import DeadlineGuard
from loreley_crawler.connectors.web.retry import EnumerationRetrier, FailureKind, TransportError
from loreley_crawler.connectors.web.transport import BodyLimit, RequestTarget
from tests.connectors.web.transport_support import (
    chunked,
    fetch,
    follow_any,
    loopback_net,
    new_pacer,
    new_transport,
    responds,
    response_bytes,
    routes,
    serving,
    short_settings,
    target,
)

BODY = b"<html>" + b"a" * 4000 + b"</html>"
GZIPPED = gzip.compress(BODY)


def fetch_error(handler, path: str = "/", **options: object) -> TransportError:
    with serving(handler) as server, pytest.raises(TransportError) as error:
        fetch(new_transport(), server.url(path), **options)
    return error.value


def redirect(location: str, *headers: str) -> bytes:
    return response_bytes(status="302 Found", headers=(f"Location: {location}", *headers))


def test_sends_only_the_fixed_headers_and_drops_set_cookie() -> None:
    handler = responds(response_bytes(BODY, headers=("Content-Type: text/html", "Set-Cookie: a=b")))
    with serving(handler) as server:
        response = fetch(new_transport(), server.url("/docs?x=1"))

    assert response.status == 200
    assert response.body == BODY
    assert response.header("content-type") == "text/html"
    assert response.header("set-cookie") is None
    [request] = server.requests
    assert request.request_line == "GET /docs?x=1 HTTP/1.1"
    assert request.headers == {
        "Host": f"127.0.0.1:{server.port}",
        "User-Agent": "Loreley-Crawler/0.1",
        "Accept": "text/html,application/xhtml+xml,text/plain,text/markdown,"
        "application/pdf;q=0.9,text/csv;q=0.9,text/tab-separated-values;q=0.9,"
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document;q=0.9,"
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;q=0.9,"
        "application/vnd.openxmlformats-officedocument.presentationml.presentation;q=0.9,"
        "*/*;q=0.1",
        "Accept-Encoding": "gzip, deflate",
        "Connection": "close",
    }


def test_resolves_once_per_hop_and_keeps_the_original_host_header() -> None:
    resolved: list[str] = []
    net = loopback_net({"site.test": ("127.0.0.1",)})

    def counting_resolve(host: str, port: int) -> list:
        resolved.append(host)
        return net.resolve(host, port)

    counting_net = WebNet(counting_resolve, True, PendingDnsThreads())
    with serving(routes({"/a": responds(redirect("/b")), "/b": responds(response_bytes())})) as s:
        fetch(new_transport(net=counting_net), s.url("/a", host="site.test"))

    assert resolved == ["site.test", "site.test"]
    assert [r.headers["Host"] for r in s.requests] == [f"site.test:{s.port}"] * 2


def test_a_new_connection_is_opened_for_every_request() -> None:
    def keep_open(exchange) -> None:
        exchange.send(response_bytes(b"ok"))
        exchange.wait(0.5)

    with serving(keep_open) as server:
        transport = new_transport()
        fetch(transport, server.url())
        fetch(transport, server.url())

    assert server.num_connections == 2


@pytest.mark.parametrize("status", ["301", "302", "303", "307", "308"])
def test_follows_redirects_one_step_at_a_time(status: str) -> None:
    moved = response_bytes(status=f"{status} Moved", headers=("Location: b", "Set-Cookie: s=1"))
    steps: list[tuple[str, str]] = []

    def follow(current: RequestTarget, location: str) -> RequestTarget:
        steps.append((current.url, location))
        return follow_any(current, location)

    with serving(routes({"/d/a": responds(moved), "/d/b": responds(response_bytes(b"ok"))})) as s:
        response = fetch(new_transport(), s.url("/d/a"), follow=follow)

    assert steps == [(s.url("/d/a"), "b")]
    assert response.target.url == s.url("/d/b")
    assert [passed.url for passed in response.redirected_from] == [s.url("/d/a")]
    assert response.body == b"ok"
    assert all("Referer" not in r.headers and "Cookie" not in r.headers for r in s.requests)


def test_setting_a_cookie_and_redirecting_to_the_same_url_is_a_loop() -> None:
    error = fetch_error(responds(redirect("/login", "Set-Cookie: session=1")), "/login")

    assert error.kind is FailureKind.REDIRECT_LOOP


def test_detects_a_loop_across_two_urls() -> None:
    error = fetch_error(
        routes({"/a": responds(redirect("/b")), "/b": responds(redirect("/a"))}), "/a"
    )

    assert error.kind is FailureKind.REDIRECT_LOOP
    assert error.url.endswith("/a")


def test_the_same_url_can_be_redirected_to_again_in_another_request() -> None:
    with serving(routes({"/a": responds(redirect("/b")), "/b": responds(response_bytes())})) as s:
        transport = new_transport()
        fetch(transport, s.url("/a"))
        assert fetch(transport, s.url("/a")).status == 200


def numbered_redirects(exchange) -> None:
    exchange.send(redirect(f"/{int(exchange.request.path[1:]) + 1}"))


@pytest.mark.parametrize(("max_redirects", "num_requests"), [(None, 6), (0, 1), (2, 3)])
def test_stops_after_too_many_redirects(max_redirects: int | None, num_requests: int) -> None:
    followed: list[str] = []

    def follow(current: RequestTarget, location: str) -> RequestTarget:
        followed.append(location)
        return follow_any(current, location)

    with serving(numbered_redirects) as server, pytest.raises(TransportError) as error:
        fetch(new_transport(), server.url("/0"), follow=follow, max_redirects=max_redirects)

    assert error.value.kind is FailureKind.TOO_MANY_REDIRECTS
    assert len(server.requests) == num_requests
    # 上限を超える段の `follow` は呼ばない。
    assert len(followed) == num_requests - 1


def test_a_refusal_by_follow_propagates_and_sends_nothing_more() -> None:
    class OutOfRange(Exception):
        pass

    def refuse(current: RequestTarget, location: str) -> RequestTarget:
        raise OutOfRange

    with serving(responds(redirect("/elsewhere"))) as server, pytest.raises(OutOfRange):
        fetch(new_transport(), server.url(), follow=refuse)

    assert len(server.requests) == 1


def test_follow_can_send_another_request() -> None:
    table = {
        "/a": responds(redirect("/b")),
        "/b": responds(response_bytes(b"ok")),
        "/robots.txt": responds(response_bytes(b"rules")),
    }
    bodies: list[bytes | None] = []
    with serving(routes(table)) as server:
        transport = new_transport()

        def follow(current: RequestTarget, location: str) -> RequestTarget:
            bodies.append(fetch(transport, server.url("/robots.txt")).body)
            return follow_any(current, location)

        assert fetch(transport, server.url("/a"), follow=follow).body == b"ok"

    assert bodies == [b"rules"]


def test_every_redirect_step_checks_the_address() -> None:
    net = loopback_net({"inside.test": ("10.1.2.3",)})
    with serving(responds(redirect("http://inside.test/secret"))) as server:
        transport = new_transport(net=net, denied_networks=(ip_network("10.0.0.0/8"),))
        with pytest.raises(TransportError) as error:
            fetch(transport, server.url())

    assert error.value.kind is FailureKind.ADDRESS_DENIED
    assert error.value.url == "http://inside.test/secret"


def test_a_redirect_to_the_metadata_address_is_denied() -> None:
    error = fetch_error(responds(redirect("http://169.254.169.254/latest/meta-data/")))

    assert error.kind is FailureKind.ADDRESS_DENIED


@pytest.mark.parametrize("host", ["127.0.0.1", "127.1", "localhost", "0.0.0.0", "2130706433"])
def test_the_default_net_never_connects_to_loopback(host: str) -> None:
    with serving(responds(response_bytes())) as server:
        transport = new_transport(net=WebNet())
        with pytest.raises(TransportError) as error:
            fetch(transport, f"http://{host}:{server.port}/")

    assert error.value.kind is FailureKind.ADDRESS_DENIED
    assert server.num_connections == 0


@pytest.mark.parametrize(
    "location", ["http://[::1]/", "http://[::ffff:127.0.0.1]/", "http://[fd00:ec2::254]/"]
)
def test_the_default_net_denies_ipv6_literals(location: str) -> None:
    transport = new_transport(net=WebNet())

    with pytest.raises(TransportError) as error:
        fetch(transport, location)

    assert error.value.kind is FailureKind.ADDRESS_DENIED


def test_a_redirect_without_location_is_returned_as_it_is() -> None:
    with serving(responds(response_bytes(status="302 Found"))) as server:
        response = fetch(new_transport(), server.url(), body_policy=lambda head: None)

    assert (response.status, response.body) == (302, None)


def test_a_utf8_location_is_decoded() -> None:
    moved = "HTTP/1.1 302 Found\r\nLocation: /ページ\r\nContent-Length: 0\r\n\r\n".encode()
    locations: list[str] = []

    def follow(current: RequestTarget, location: str) -> RequestTarget:
        locations.append(location)
        return target(current.url + "next")

    with serving(routes({"/": responds(moved), "/next": responds(response_bytes())})) as server:
        fetch(new_transport(), server.url(), follow=follow)

    assert locations == ["/ページ"]


@pytest.mark.parametrize(
    "headers",
    [("Location: /a", "Location: /b"), ("Location: /\x83y",)],
    ids=["two different values", "not utf-8"],
)
def test_an_ambiguous_location_is_a_bad_response(headers: tuple[str, ...]) -> None:
    error = fetch_error(responds(response_bytes(status="302 Found", headers=headers)))

    assert error.kind is FailureKind.BAD_RESPONSE


def raw(*lines: str, body: bytes = b"") -> bytes:
    return "\r\n".join(lines).encode("latin-1") + b"\r\n\r\n" + body


OK = "HTTP/1.1 200 OK"
TE_CHUNKED = "Transfer-Encoding: chunked"
CE_GZIP = "Content-Encoding: gzip"

TRUNCATED_RESPONSES = {
    "closed without a response": b"",
    "closed inside a header line": b"HTTP/1.1 200 OK\r\nContent-Ty",
    "closed after the status line": b"HTTP/1.1 200 OK\r\n",
    "closed after a header line": b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n",
    "shorter than Content-Length": raw(OK, "Content-Length: 9999", body=BODY),
    "shorter than repeated Content-Length": raw(OK, "Content-Length: 9999, 9999", body=BODY),
    "short gzip": raw(OK, "Content-Length: 9999", CE_GZIP, body=GZIPPED[:20]),
    "short but complete gzip stream": raw(OK, "Content-Length: 9999", CE_GZIP, body=GZIPPED),
    "inside a chunk": raw(OK, TE_CHUNKED, body=b"100\r\nabc"),
    "before the last chunk": raw(OK, TE_CHUNKED, body=b"3\r\nabc\r\n"),
    "before the first chunk": raw(OK, TE_CHUNKED),
    "inside a gzip chunk": raw(OK, TE_CHUNKED, CE_GZIP, body=b"14\r\n" + GZIPPED[:10]),
    # 長さを示さない応答は、圧縮データの終わりが唯一の終わりの目印になる。
    "cut gzip closed by the server": response_bytes(
        GZIPPED[:30], headers=(CE_GZIP,), content_length=False
    ),
    "cut deflate closed by the server": response_bytes(
        zlib.compress(BODY)[:20], headers=("Content-Encoding: deflate",), content_length=False
    ),
}

BAD_RESPONSES = {
    "not a status line": b"garbage\r\n\r\n",
    "status line cut off": b"HTTP/1.1 2",
    "unknown protocol": b"HTTP/9.9 200 OK\r\n\r\n",
    "header without colon": raw(OK, "foo bar baz", "Content-Length: 0"),
    "non-numeric Content-Length": raw(OK, "Content-Length: abc", body=BODY),
    "negative Content-Length": raw(OK, "Content-Length: -1", body=BODY),
    "signed Content-Length": raw(OK, "Content-Length: +3", body=b"abc"),
    "huge Content-Length": raw(OK, "Content-Length: " + "9" * 5000, body=BODY),
    "two different Content-Length": raw(OK, "Content-Length: 3", "Content-Length: 4"),
    "unsupported Transfer-Encoding": raw(OK, "Transfer-Encoding: gzip, chunked"),
    "two Transfer-Encoding": raw(OK, TE_CHUNKED, TE_CHUNKED, body=chunked(b"abc")),
    "space after chunked": raw(OK, TE_CHUNKED + " ", body=chunked(b"abc")),
    "tab after chunked": raw(OK, TE_CHUNKED + "\t", body=chunked(b"abc")),
    "longer than repeated Content-Length": raw(OK, "Content-Length: 5, 5", body=b"0123456789"),
    "too many headers": raw(OK, *[f"X-{i}: 1" for i in range(200)]),
    "header line too long": raw(OK, "X: " + "a" * 70_000),
}

UNDECODABLE_RESPONSES = {
    "not gzip": response_bytes(b"abc", headers=(CE_GZIP,)),
    "six layers": response_bytes(b"abc", headers=("Content-Encoding: " + "gzip, " * 5 + "gzip",)),
    "unsupported brotli": response_bytes(b"abc", headers=("Content-Encoding: br",)),
    "unsupported mixed": response_bytes(GZIPPED, headers=("Content-Encoding: gzip, br",)),
    # 本文の区切りは正しいのに、圧縮データが途中で終わる(urllib3 は例外を出さない)。
    "cut gzip with Content-Length": response_bytes(GZIPPED[:30], headers=(CE_GZIP,)),
    "cut gzip in complete chunks": raw(OK, TE_CHUNKED, CE_GZIP, body=chunked(GZIPPED[:30])),
    "gzip without trailer": response_bytes(GZIPPED[:-4], headers=(CE_GZIP,)),
    "cut deflate": response_bytes(zlib.compress(BODY)[:20], headers=("Content-Encoding: deflate",)),
    "cut second member": response_bytes(GZIPPED + GZIPPED[:30], headers=(CE_GZIP,)),
    "cut inner layer": response_bytes(
        gzip.compress(GZIPPED[:30]), headers=("Content-Encoding: gzip, gzip",)
    ),
}


@pytest.mark.parametrize(
    ("kind", "payload"),
    [
        pytest.param(kind, payload, id=f"{kind}: {name}")
        for kind, payloads in (
            (FailureKind.TRUNCATED, TRUNCATED_RESPONSES),
            (FailureKind.BAD_RESPONSE, BAD_RESPONSES),
            (FailureKind.DECODE_ERROR, UNDECODABLE_RESPONSES),
        )
        for name, payload in payloads.items()
    ],
)
def test_broken_responses(
    kind: FailureKind, payload: bytes, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        error = fetch_error(responds(payload), "/page?secret=1")

    assert error.kind is kind
    assert "secret" not in str(error)
    assert error.__suppress_context__
    assert error.__cause__ is None
    # urllib3 の警告は URL を含むので、出る前に失敗にする。
    assert not [r for r in caplog.records if "secret" in r.getMessage()]


def test_a_zlib_error_from_the_final_flush_is_a_decode_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken_flush(decoder: GzipDecoder) -> bytes:
        raise zlib.error("broken")

    monkeypatch.setattr(GzipDecoder, "flush", broken_flush)

    error = fetch_error(responds(response_bytes(GZIPPED, headers=(CE_GZIP,))))

    assert error.kind is FailureKind.DECODE_ERROR


def raw_deflate(data: bytes) -> bytes:
    compressor = zlib.compressobj(wbits=-zlib.MAX_WBITS)
    return compressor.compress(data) + compressor.flush()


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        (response_bytes(GZIPPED, headers=(CE_GZIP,)), BODY),
        (response_bytes(GZIPPED, headers=("Content-Encoding: x-gzip",)), BODY),
        (response_bytes(zlib.compress(BODY), headers=("Content-Encoding: deflate",)), BODY),
        (response_bytes(raw_deflate(BODY), headers=("Content-Encoding: deflate",)), BODY),
        (
            response_bytes(gzip.compress(GZIPPED), headers=("Content-Encoding: gzip, gzip",)),
            BODY,
        ),
        (response_bytes(GZIPPED + GZIPPED, headers=(CE_GZIP,)), BODY + BODY),
        (response_bytes(GZIPPED + b"\x00\x00\x00", headers=(CE_GZIP,)), BODY),
        (response_bytes(BODY, headers=("Content-Encoding: identity",)), BODY),
        # 生の UTF-8 のヘッダ(0x85 を含む)は、不正なヘッダとは扱わない。
        (raw(OK, "X-Title: \xe5\x85\xa8", "Content-Length: 3", body=b"abc"), b"abc"),
        (response_bytes(headers=(CE_GZIP,)), b""),
        (response_bytes(headers=(CE_GZIP,), content_length=False), b""),
        (raw(OK, TE_CHUNKED, CE_GZIP, body=b"0\r\n\r\n"), b""),
        (raw(OK, TE_CHUNKED, CE_GZIP, body=chunked(GZIPPED)), BODY),
        (raw(OK, TE_CHUNKED, "Content-Length: abc", body=chunked(BODY)), BODY),
        (raw(OK, "Content-Length: 3", "Content-Length: 3", body=b"abc"), b"abc"),
        # 長さの指定のない応答の終わりは、区別できない(設計 6.1 の残るリスク)。
        (response_bytes(BODY, content_length=False), BODY),
    ],
    ids=[
        "gzip",
        "x-gzip",
        "deflate",
        "raw deflate",
        "two layers",
        "two members",
        "trailing padding",
        "identity",
        "raw UTF-8 header",
        "empty with gzip",
        "empty with gzip closed by the server",
        "empty chunked with gzip",
        "chunked gzip",
        "chunked overrides Content-Length",
        "repeated same Content-Length",
        "closed by the server",
    ],
)
def test_complete_bodies(payload: bytes, expected: bytes) -> None:
    with serving(responds(payload)) as server:
        assert fetch(new_transport(), server.url()).body == expected


def test_a_body_of_exactly_the_limit_is_accepted() -> None:
    with serving(responds(response_bytes(b"a" * 10))) as server:
        response = fetch(new_transport(), server.url(), body_policy=lambda head: BodyLimit(10))

    assert response.body == b"a" * 10


@pytest.mark.parametrize(
    "payload",
    [
        response_bytes(b"a" * 11),
        response_bytes(b"a" * 11, content_length=False),
        raw(OK, TE_CHUNKED, body=chunked(b"a" * 11)),
        response_bytes(gzip.compress(b"a" * 11), headers=(CE_GZIP,)),
    ],
    ids=["Content-Length", "closed by the server", "chunked", "gzip"],
)
def test_a_body_over_the_limit_fails(payload: bytes) -> None:
    error = fetch_error(responds(payload), body_policy=lambda head: BodyLimit(10))

    assert error.kind is FailureKind.BODY_TOO_LARGE


def test_a_declared_length_over_the_limit_fails_without_reading() -> None:
    def never_sends_the_body(exchange) -> None:
        exchange.send(raw(OK, "Content-Length: 1000000000"))
        exchange.wait()

    started_at = time.monotonic()
    error = fetch_error(never_sends_the_body, body_policy=lambda head: BodyLimit(10))

    assert error.kind is FailureKind.BODY_TOO_LARGE
    assert time.monotonic() - started_at < 2


@pytest.mark.parametrize(
    ("payload", "expected", "truncated"),
    [
        (response_bytes(b"0123456789abcdef"), b"0123456789", True),
        (
            response_bytes(gzip.compress(b"0123456789abcdef"), headers=(CE_GZIP,)),
            b"0123456789",
            True,
        ),
        (response_bytes(b"0123456789"), b"0123456789", False),
    ],
)
def test_truncating_limit_returns_the_head_of_the_body(
    payload: bytes, expected: bytes, truncated: bool
) -> None:
    with serving(responds(payload)) as server:
        response = fetch(
            new_transport(),
            server.url(),
            body_policy=lambda head: BodyLimit(10, truncate=True),
        )

    assert (response.body, response.truncated) == (expected, truncated)


def bomb(num_bytes: int, layers: int) -> bytes:
    compressor = zlib.compressobj(9, zlib.DEFLATED, 16 + zlib.MAX_WBITS)
    block = bytes(1024 * 1024)
    data = b"".join(compressor.compress(block) for _ in range(num_bytes // len(block)))
    data += compressor.flush()
    for _ in range(layers - 1):
        data = gzip.compress(data)
    return data


@pytest.mark.parametrize("layers", [1, 2, 5])
def test_a_compression_bomb_stops_at_the_limit_without_expanding_it_all(layers: int) -> None:
    encoding = "Content-Encoding: " + ", ".join(["gzip"] * layers)
    payload = response_bytes(bomb(64 * 1024 * 1024, layers), headers=(encoding,))
    tracemalloc.start()
    try:
        error = fetch_error(responds(payload))
        _, peak_bytes = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert error.kind is FailureKind.BODY_TOO_LARGE
    # 上限(`MAX_BYTES` は 1 MiB)の分と作業領域だけで、展開後の 64 MiB は確保しない。
    assert peak_bytes < 16 * 1024 * 1024


def test_skipped_bodies_are_not_read() -> None:
    def never_sends_the_body(exchange) -> None:
        exchange.send(raw(OK, "Content-Length: 100", "Content-Type: image/png"))
        exchange.wait()

    started_at = time.monotonic()
    with serving(never_sends_the_body) as server:
        response = fetch(new_transport(), server.url(), body_policy=lambda head: None)

    assert response.body is None
    assert response.head.content_length == 100
    assert time.monotonic() - started_at < 2


def trickled_headers(exchange) -> None:
    exchange.send(b"HTTP/1.1 200 OK\r\nX-Slow: ")
    exchange.trickle(b"a" * 1000)


def trickled_body(exchange) -> None:
    exchange.send(raw(OK, "Content-Length: 100000"))
    exchange.trickle(b"a" * 1000)


def trickled_body_closed_by_server(exchange) -> None:
    # 期限の `shutdown` は本文の終わりと区別できず、読み取りは例外なく終わる。
    exchange.send(raw(OK))
    exchange.trickle(b"a" * 1000)


def trickled_gzip(exchange) -> None:
    # 復号器が出力を出すまで `read1` が戻らないので、受信のタイムアウトでは止まらない。
    exchange.send(raw(OK, CE_GZIP, "Content-Length: 100000"))
    exchange.trickle(gzip.compress(BODY))


def trickled_redirect(exchange) -> None:
    exchange.send(b"HTTP/1.1 302 Found\r\nLocation: /next\r\nX-Slow: ")
    exchange.trickle(b"a" * 1000)


@pytest.mark.parametrize(
    "handler",
    [
        trickled_headers,
        trickled_body,
        trickled_body_closed_by_server,
        trickled_gzip,
        trickled_redirect,
    ],
)
def test_the_deadline_stops_slow_responses(handler) -> None:
    deadline_secs = 1.0
    with serving(handler) as server:
        transport = new_transport(request_deadline_seconds=deadline_secs)
        started_at = time.monotonic()
        with pytest.raises(TransportError) as error:
            fetch(transport, server.url())
        elapsed_secs = time.monotonic() - started_at

    assert error.value.kind is FailureKind.TIMEOUT
    assert error.value.detail == "request deadline exceeded"
    # 元の例外(URL や応答の内容を含みうる)は、連鎖に残さない。
    assert error.value.__suppress_context__ or error.value.__context__ is None
    assert deadline_secs - 0.1 <= elapsed_secs < deadline_secs + 1
    assert len(server.requests) == 1


def test_a_silent_server_hits_the_read_timeout() -> None:
    with serving(lambda exchange: exchange.wait()) as server:
        transport = new_transport(read_timeout_seconds=0.3)
        started_at = time.monotonic()
        with pytest.raises(TransportError) as error:
            fetch(transport, server.url())

    assert error.value.kind is FailureKind.TIMEOUT
    assert time.monotonic() - started_at < 2


def test_an_unresolvable_host_is_a_connect_failure() -> None:
    with pytest.raises(TransportError) as error:
        fetch(new_transport(), "http://unknown.test/")

    assert (error.value.kind, error.value.detail) == (FailureKind.CONNECT, "gaierror")


def test_hanging_name_resolution_is_bounded_by_the_deadline() -> None:
    net = WebNet(lambda host, port: time.sleep(3) or [], True, PendingDnsThreads())
    transport = new_transport(net=net, request_deadline_seconds=0.5)
    started_at = time.monotonic()

    with pytest.raises(TransportError) as error:
        fetch(transport, "http://slow.test/")

    # 名前解決の待ちと期限の Timer は同じ時刻に切れるので、どちらの分類にもなりうる。
    assert error.value.kind.is_retryable
    assert time.monotonic() - started_at < 1.5


def test_a_refused_connection_is_a_connect_failure() -> None:
    with socket.create_server(("127.0.0.1", 0)) as listener:
        port = listener.getsockname()[1]

    with pytest.raises(TransportError) as error:
        fetch(new_transport(), f"http://127.0.0.1:{port}/")

    assert error.value.kind is FailureKind.CONNECT
    assert error.value.detail == "NewConnectionError ECONNREFUSED"


def test_tries_the_addresses_in_order() -> None:
    # サーバは 127.0.0.1 だけで待ち受けるので、::1 は失敗する。
    net = loopback_net({"site.test": ("::1", "127.0.0.1")})
    with serving(responds(response_bytes(b"ok"))) as server:
        response = fetch(new_transport(net=net), server.url(host="site.test"))

    assert response.body == b"ok"


def replace_sockets_with_unreachable(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, float]]:
    """接続できないソケットに差し替え、`dup`(期限への登録)と `connect` の記録を返す。"""
    calls: list[tuple[str, float]] = []

    class UnreachableSocket:
        def __init__(self, *args: object) -> None:
            self.wait_secs = 0.0

        def dup(self) -> "UnreachableSocket":
            calls.append(("dup", 0.0))
            return UnreachableSocket()

        def setsockopt(self, *args: object) -> None:
            pass

        def settimeout(self, wait_secs: float) -> None:
            self.wait_secs = wait_secs

        def connect(self, address: tuple) -> None:
            calls.append(("connect", self.wait_secs))
            time.sleep(min(self.wait_secs, 0.2))
            raise TimeoutError

        def shutdown(self, how: int) -> None:
            pass

        def close(self) -> None:
            pass

    monkeypatch.setattr(transport_module.socket, "socket", UnreachableSocket)
    return calls


def test_the_socket_is_registered_before_connect_and_waits_within_the_deadline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = replace_sockets_with_unreachable(monkeypatch)
    transport = new_transport(
        net=loopback_net({"site.test": ("10.0.0.1",)}),
        connect_timeout_seconds=10,
        request_deadline_seconds=0.5,
    )

    with pytest.raises(TransportError):
        fetch(transport, "http://site.test/")

    assert [name for name, _ in calls] == ["dup", "connect"]
    assert 0 < calls[1][1] <= 0.5


def test_a_deadline_expiring_before_connect_sends_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    deadline_secs = 0.3
    register = DeadlineGuard.register

    def register_then_stall(guard: DeadlineGuard, sock: socket.socket) -> None:
        register(guard, sock)
        time.sleep(deadline_secs + 0.2)

    monkeypatch.setattr(DeadlineGuard, "register", register_then_stall)
    with serving(lambda exchange: exchange.wait()) as server:
        transport = new_transport(request_deadline_seconds=deadline_secs, read_timeout_seconds=2)
        started_at = time.monotonic()
        with pytest.raises(TransportError) as error:
            fetch(transport, server.url())
        elapsed_secs = time.monotonic() - started_at

    assert error.value.detail == "request deadline exceeded"
    assert elapsed_secs < deadline_secs + 1
    assert server.requests == []


def test_the_connect_timeout_is_shared_by_all_addresses(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = replace_sockets_with_unreachable(monkeypatch)
    net = loopback_net({"site.test": tuple(f"10.0.0.{i}" for i in range(1, 10))})
    transport = new_transport(net=net, connect_timeout_seconds=0.5)

    with pytest.raises(TransportError) as error:
        fetch(transport, "http://site.test/")

    assert error.value.kind is FailureKind.TIMEOUT
    waits = [wait_secs for name, wait_secs in calls if name == "connect"]
    assert 2 <= len(waits) <= 4
    assert waits == sorted(waits, reverse=True)
    assert waits[0] <= 0.5


def test_interrupt_stops_before_the_request() -> None:
    with serving(responds(response_bytes())) as server, pytest.raises(ConnectorInterrupted):
        fetch(new_transport(pacer=new_pacer(lambda: True)), server.url())

    assert server.num_connections == 0


def test_interrupt_stops_before_the_next_redirect_step() -> None:
    interrupted: list[bool] = []

    def follow(current: RequestTarget, location: str) -> RequestTarget:
        interrupted.append(True)
        return follow_any(current, location)

    pacer = new_pacer(lambda: bool(interrupted))
    with serving(responds(redirect("/next"))) as server, pytest.raises(ConnectorInterrupted):
        fetch(new_transport(pacer=pacer), server.url(), follow=follow)

    assert len(server.requests) == 1


class RecordingPacer:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def wait(self, origin) -> None:
        self.calls.append(("wait",))

    def finished(self, origin) -> None:
        self.calls.append(("finished",))

    def defer(self, origin, retry_after_secs: float) -> None:
        self.calls.append(("defer", retry_after_secs))


@pytest.mark.parametrize("status", ["429 Too Many Requests", "503 Service Unavailable"])
def test_retry_after_is_passed_to_the_pacer(status: str) -> None:
    pacer = RecordingPacer()
    with serving(responds(response_bytes(status=status, headers=("Retry-After: 7",)))) as server:
        fetch(new_transport(pacer=pacer), server.url())

    assert pacer.calls == [("wait",), ("defer", 7), ("finished",)]


def test_retry_after_on_other_statuses_is_ignored() -> None:
    pacer = RecordingPacer()
    payload = response_bytes(status="502 Bad Gateway", headers=("Retry-After: 7",))
    with serving(responds(payload)) as server:
        fetch(new_transport(pacer=pacer), server.url())

    assert pacer.calls == [("wait",), ("finished",)]


def test_every_redirect_step_is_paced_and_failures_count() -> None:
    pacer = RecordingPacer()
    handler = routes({"/a": responds(redirect("/b")), "/b": responds(b"")})
    with serving(handler) as server, pytest.raises(TransportError):
        fetch(new_transport(pacer=pacer), server.url("/a"))

    assert pacer.calls == [("wait",), ("finished",)] * 2


def num_open_fds() -> int:
    return len(os.listdir("/dev/fd"))


def test_no_file_descriptors_are_left_open() -> None:
    table = {
        "/ok": responds(response_bytes(b"ok")),
        "/moved": responds(redirect("/ok")),
        "/broken": responds(b"garbage\r\n\r\n"),
        "/slow": trickled_headers,
    }
    with serving(routes(table)) as server:
        transport = new_transport(request_deadline_seconds=0.3)
        fetch(transport, server.url("/ok"))
        num_fds = num_open_fds()
        for path in ("/moved", "/broken", "/slow", "/ok"):
            with contextlib.suppress(TransportError):
                fetch(transport, server.url(path))
        # サーバ側の接続は、サーバのスレッドが閉じるまで少し残る。
        deadline = time.monotonic() + 9
        while num_open_fds() > num_fds and time.monotonic() < deadline:
            time.sleep(0.05)

        assert num_open_fds() <= num_fds


@pytest.mark.parametrize(
    "overrides",
    [{"scheme": "file"}, {"host": ""}, {"port": 0}, {"request_target": "http://a/"}],
)
def test_request_target_rejects_what_cannot_be_requested(overrides: dict) -> None:
    values = {
        "url": "http://site.test/",
        "scheme": "http",
        "host": "site.test",
        "port": 80,
        "request_target": "/",
    } | overrides

    with pytest.raises(ValueError):
        RequestTarget(**values)


def test_the_pacing_wait_is_not_counted_in_the_deadline() -> None:
    pacer = new_pacer(interval_secs=0.6)
    with serving(responds(response_bytes(b"ok"))) as server:
        transport = new_transport(pacer=pacer, request_deadline_seconds=0.4)
        fetch(transport, server.url())

        assert fetch(transport, server.url()).body == b"ok"


def test_every_redirect_step_has_its_own_deadline() -> None:
    def after_a_while(data: bytes):
        def handler(exchange) -> None:
            exchange.wait(0.6)
            exchange.send(data)

        return handler

    table = {
        "/a": after_a_while(redirect("/b")),
        "/b": after_a_while(response_bytes(b"ok")),
    }
    with serving(routes(table)) as server:
        transport = new_transport(request_deadline_seconds=1.0)

        assert fetch(transport, server.url("/a")).body == b"ok"


def has_ipv6_loopback() -> bool:
    try:
        with socket.create_server(("::1", 0), family=socket.AF_INET6):
            return True
    except OSError:
        return False


@pytest.mark.skipif(not has_ipv6_loopback(), reason="IPv6 のループバックがない")
def test_connects_to_an_ipv6_literal() -> None:
    with serving(responds(response_bytes(b"ok")), address="::1") as server:
        response = fetch(new_transport(), server.url(host="[::1]"))

    assert response.body == b"ok"
    assert server.requests[0].headers["Host"] == f"[::1]:{server.port}"


def test_sends_the_configured_user_agent() -> None:
    with serving(responds(response_bytes())) as server:
        fetch(new_transport(user_agent="Custom-Crawler/9"), server.url())

    assert server.requests[0].headers["User-Agent"] == "Custom-Crawler/9"


@pytest.mark.parametrize(
    ("first_response", "min_waited_secs"),
    [
        (b"HTTP/1.1 200 OK\r\nContent-Length: 10\r\n\r\nabc", 0),
        (response_bytes(status="429 Too Many Requests", headers=("Retry-After: 7",)), 7),
    ],
    ids=["truncated", "429 with Retry-After"],
)
def test_the_enumeration_retrier_retries_requests_of_the_transport(
    first_response: bytes, min_waited_secs: float
) -> None:
    responses = [first_response, response_bytes(b"ok")]
    waits: list[float] = []
    retrier = EnumerationRetrier(short_settings(), sleep=waits.append)
    # `Retry-After` はペーシングにも反映されるので、そちらの待ちも差し替える。
    transport = new_transport(pacer=new_pacer(sleep=lambda secs: None))

    with serving(lambda exchange: exchange.send(responses.pop(0))) as server:
        response = retrier.run(lambda: fetch(transport, server.url()), display_url="(test)")

    assert response.body == b"ok"
    assert retrier.retries_used == 1
    assert sum(waits) >= min_waited_secs


def test_the_origin_distinguishes_scheme_host_and_port() -> None:
    urls = [
        "http://site.test/",
        "https://site.test/",
        "http://site.test:8080/",
        "http://other.test/",
    ]

    assert len({target(url).origin for url in urls}) == len(urls)
    assert target("http://site.test/a").origin == target("http://site.test:80/b").origin
