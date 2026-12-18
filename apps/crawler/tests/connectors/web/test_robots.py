"""`robots` のテスト(Web 設計書 13.1 の `robots` の行)。robots.txt は 127.0.0.1 から返す。"""

import logging
import socket
from collections.abc import Iterator, Mapping
from contextlib import contextmanager

import pytest

from loreley_crawler.connectors.interface import ConnectorInterrupted
from loreley_crawler.connectors.web.address_guard import PendingDnsThreads, WebNet
from loreley_crawler.connectors.web.html_links import RobotsDirectives
from loreley_crawler.connectors.web.pacing import Pacer
from loreley_crawler.connectors.web.retry import EnumerationRetrier, FailureKind
from loreley_crawler.connectors.web.robots import (
    RobotsPolicy,
    RobotsUnavailable,
    parse_x_robots_tag,
    to_request_target,
)
from loreley_crawler.connectors.web.settings import WebSettings
from tests.connectors.web.transport_support import (
    Exchange,
    Handler,
    LocalServer,
    fetch,
    loopback_net,
    new_pacer,
    new_transport,
    responds,
    response_bytes,
    serving,
)

DENY_PRIVATE = b"User-agent: *\nDisallow: /private\n"


def robots_response(
    body: bytes = b"", *, status: str = "200 OK", headers: tuple[str, ...] = ()
) -> Handler:
    return responds(response_bytes(body, status=status, headers=headers))


def redirect_to(location: str, *, status: str = "302 Found") -> Handler:
    return robots_response(status=status, headers=(f"Location: {location}",))


def new_policy(
    *,
    pacer: Pacer | None = None,
    net: WebNet | None = None,
    max_bytes: int = 512 * 1024,
    obey: bool = True,
    **settings: object,
) -> RobotsPolicy:
    pacer = pacer or new_pacer()
    transport = new_transport(pacer=pacer, net=net, **settings)
    return RobotsPolicy(transport, pacer=pacer, max_bytes=max_bytes, obey=obey)


def new_retrier() -> EnumerationRetrier:
    return EnumerationRetrier(WebSettings(), sleep=lambda _secs: None, random_source=lambda: 0.0)


@contextmanager
def site(table: Mapping[str, Handler]) -> Iterator[LocalServer]:
    """パスごとの応答。表にないパスには応答せずに閉じる。"""

    def handler(exchange: Exchange) -> None:
        respond = table.get(exchange.request.path)
        if respond is not None:
            respond(exchange)

    with serving(handler) as server:
        yield server


def requested_paths(server: LocalServer) -> list[str]:
    return [request.path for request in server.requests]


def unavailable(handler: Handler, *, retrier: EnumerationRetrier | None = None) -> tuple:
    """robots.txt の応答が `handler` のときの、`RobotsUnavailable` と要求の回数。"""
    with site({"/robots.txt": handler}) as server, pytest.raises(RobotsUnavailable) as error:
        new_policy().is_allowed(server.url("/page"), retrier=retrier)
    return error.value, len(server.requests)


def test_fetches_the_rules_once_per_origin_and_applies_them() -> None:
    with site({"/robots.txt": robots_response(DENY_PRIVATE)}) as server:
        policy = new_policy()
        assert policy.is_allowed(server.url("/docs/a?x=1"))
        assert not policy.is_allowed(server.url("/private/b"))
        # `/robots.txt` 自体は規則の対象外。
        assert policy.is_allowed(server.url("/robots.txt"))

    assert requested_paths(server) == ["/robots.txt"]


def test_keeps_the_rules_of_each_host_separately() -> None:
    def handler(exchange: Exchange) -> None:
        is_first = exchange.request.headers["Host"].startswith("a.test")
        exchange.send(response_bytes(DENY_PRIVATE if is_first else b""))

    net = loopback_net({"a.test": ("127.0.0.1",), "b.test": ("127.0.0.1",)})
    with serving(handler) as server:
        policy = new_policy(net=net)
        assert not policy.is_allowed(server.url("/private", host="a.test"))
        assert policy.is_allowed(server.url("/private", host="b.test"))
        assert not policy.is_allowed(server.url("/private/2", host="a.test"))

    assert requested_paths(server) == ["/robots.txt", "/robots.txt"]


@pytest.mark.parametrize(
    ("group", "applies"),
    [
        ("Loreley-Crawler", True),
        ("loreley-crawler", True),
        ("LORELEY-CRAWLER", True),
        ("*", True),
        ("crawler", False),
        ("Loreley-Crawler-News", False),
        ("OtherBot", False),
    ],
)
def test_matches_groups_by_the_product_token(group: str, applies: bool) -> None:
    body = f"User-agent: {group}\nDisallow: /private\n".encode()
    # `User-Agent` の設定値を変えても、照合は製品トークンで行う。
    with site({"/robots.txt": robots_response(body)}) as server:
        policy = new_policy(user_agent="Mozilla/5.0 (compatible; OtherBot/1.0)")
        allowed = policy.is_allowed(server.url("/private"))

    assert allowed is not applies


def test_reads_rules_after_a_byte_order_mark() -> None:
    with site({"/robots.txt": robots_response(b"\xef\xbb\xbf" + DENY_PRIVATE)}) as server:
        assert not new_policy().is_allowed(server.url("/private"))


@pytest.mark.parametrize("newline", [b"\n", b"\r\n", b"\r"])
def test_uses_only_complete_lines_within_the_size_limit(newline: bytes) -> None:
    head = newline.join([b"User-agent: *", b"Disallow: /secret", b""])
    # 上限が `Disallow: /private` の `/` の直後で切る。切れた行を使うと、全部が拒否になる。
    body = head + b"Disallow: /private" + newline + b"Disallow: /late" + newline
    with site({"/robots.txt": robots_response(body)}) as server:
        policy = new_policy(max_bytes=len(head + b"Disallow: /"))
        assert not policy.is_allowed(server.url("/secret"))
        assert policy.is_allowed(server.url("/docs"))
        assert policy.is_allowed(server.url("/private"))
        assert policy.is_allowed(server.url("/late"))


def test_cuts_off_the_rules_beyond_512_kib() -> None:
    filler = b"# " + b"x" * 1000 + b"\n"
    body = DENY_PRIVATE + filler * 530 + b"Disallow: /late\n"
    with site({"/robots.txt": robots_response(body)}) as server:
        policy = new_policy(max_bytes=WebSettings().robots_max_bytes)
        assert not policy.is_allowed(server.url("/private"))
        assert policy.is_allowed(server.url("/late"))


@pytest.mark.parametrize(
    "status",
    [
        "204 No Content",
        "400 Bad Request",
        "401 Unauthorized",
        "403 Forbidden",
        "404 Not Found",
        "410 Gone",
        "451 Unavailable For Legal Reasons",
    ],
)
def test_allows_everything_without_rules(status: str) -> None:
    body = b"" if status.startswith("204") else b"User-agent: *\nDisallow: /\n"
    with site({"/robots.txt": robots_response(body, status=status)}) as server:
        assert new_policy().is_allowed(server.url("/private"), retrier=new_retrier())

    assert len(server.requests) == 1


@pytest.mark.parametrize("status", [408, 429, 502, 503, 504])
def test_retries_temporary_statuses_during_enumeration_and_then_gives_up(status: int) -> None:
    handler = robots_response(status=f"{status} x")

    error, num_requests = unavailable(handler, retrier=new_retrier())

    assert (error.detail, error.failure_kind, num_requests) == (f"HTTP {status}", None, 3)


@pytest.mark.parametrize("status", [408, 429, 503])
def test_does_not_retry_temporary_statuses_during_fetch(status: int) -> None:
    error, num_requests = unavailable(robots_response(status=f"{status} x"))

    assert (error.detail, num_requests) == (f"HTTP {status}", 1)


@pytest.mark.parametrize("status", [500, 501, 505, 300, 301, 304])
def test_treats_other_statuses_as_unavailable_without_retry(status: int) -> None:
    error, num_requests = unavailable(robots_response(status=f"{status} x"), retrier=new_retrier())

    assert (error.detail, num_requests) == (f"HTTP {status}", 1)


def test_uses_the_response_that_succeeds_after_a_retry() -> None:
    responses = [robots_response(status="503 x"), robots_response(DENY_PRIVATE)]

    with site({"/robots.txt": lambda exchange: responses.pop(0)(exchange)}) as server:
        assert not new_policy().is_allowed(server.url("/private"), retrier=new_retrier())


def test_does_not_keep_a_failure() -> None:
    responses = [robots_response(status="500 x"), robots_response(DENY_PRIVATE)]

    with site({"/robots.txt": lambda exchange: responses.pop(0)(exchange)}) as server:
        policy = new_policy()
        with pytest.raises(RobotsUnavailable):
            policy.is_allowed(server.url("/private"))
        assert not policy.is_allowed(server.url("/private"))


@pytest.mark.parametrize(
    ("response", "failure_kind", "num_requests"),
    [
        (b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\nshort", FailureKind.TRUNCATED, 3),
        (b"HTTP/1.1 200 OK\r\nContent-Length: x\r\n\r\n", FailureKind.BAD_RESPONSE, 1),
        (
            b"HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\nContent-Length: 4\r\n\r\nxxxx",
            FailureKind.DECODE_ERROR,
            1,
        ),
    ],
)
def test_treats_communication_failures_as_unavailable(
    response: bytes, failure_kind: FailureKind, num_requests: int
) -> None:
    error, actual_num_requests = unavailable(responds(response), retrier=new_retrier())

    assert (error.failure_kind, actual_num_requests) == (failure_kind, num_requests)


def test_treats_a_read_timeout_as_unavailable() -> None:
    with (
        site({"/robots.txt": lambda exchange: exchange.wait()}) as server,
        pytest.raises(RobotsUnavailable) as error,
    ):
        new_policy(read_timeout_seconds=0.2).is_allowed(server.url("/page"))

    assert error.value.failure_kind is FailureKind.TIMEOUT


def test_treats_a_refused_connection_as_unavailable_after_retries() -> None:
    with socket.create_server(("127.0.0.1", 0)) as listener:
        port = listener.getsockname()[1]
    retrier = new_retrier()

    with pytest.raises(RobotsUnavailable) as error:
        new_policy().is_allowed(f"http://127.0.0.1:{port}/page", retrier=retrier)

    assert (error.value.failure_kind, retrier.retries_used) == (FailureKind.CONNECT, 2)


def test_keeps_the_failure_kind_of_a_denied_address() -> None:
    net = WebNet(pending_dns_threads=PendingDnsThreads())

    with pytest.raises(RobotsUnavailable) as error:
        new_policy(net=net).is_allowed("http://127.0.0.1:9/page")

    assert error.value.failure_kind is FailureKind.ADDRESS_DENIED


@pytest.mark.parametrize("location", ["/static/robots.txt", "static/robots.txt", "//{netloc}/s"])
def test_follows_redirects_within_the_origin(location: str) -> None:
    def redirect(exchange: Exchange) -> None:
        netloc = exchange.request.headers["Host"]
        redirect_to(location.format(netloc=netloc))(exchange)

    target_path = "/s" if location.endswith("/s") else "/static/robots.txt"
    table = {"/robots.txt": redirect, target_path: robots_response(DENY_PRIVATE)}
    with site(table) as server:
        assert not new_policy().is_allowed(server.url("/private"))

    assert requested_paths(server) == ["/robots.txt", target_path]


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_follows_five_redirects(status: int) -> None:
    table = {"/robots.txt": redirect_to("/1", status=f"{status} x")}
    table |= {f"/{i}": redirect_to(f"/{i + 1}", status=f"{status} x") for i in range(1, 5)}
    table["/5"] = robots_response(DENY_PRIVATE)

    with site(table) as server:
        # 回数は、ページの要求の設定(`max_redirects`)に依らず 5 回。
        assert not new_policy(max_redirects=0).is_allowed(server.url("/private"))

    assert len(server.requests) == 6


def test_gives_up_on_the_sixth_redirect() -> None:
    table = {"/robots.txt": redirect_to("/1")}
    table |= {f"/{i}": redirect_to(f"/{i + 1}") for i in range(1, 6)}

    with site(table) as server, pytest.raises(RobotsUnavailable) as error:
        new_policy(max_redirects=10).is_allowed(server.url("/page"), retrier=new_retrier())

    assert error.value.failure_kind is FailureKind.TOO_MANY_REDIRECTS
    assert len(server.requests) == 6


def test_gives_up_on_a_redirect_loop() -> None:
    error, num_requests = unavailable(redirect_to("/robots.txt"), retrier=new_retrier())

    assert (error.failure_kind, num_requests) == (FailureKind.REDIRECT_LOOP, 1)


@pytest.mark.parametrize(
    "location",
    [
        "http://other.test:{port}/robots.txt",
        "http://127.0.0.1:{other_port}/robots.txt",
        "https://127.0.0.1:{port}/robots.txt",
        "ftp://127.0.0.1/robots.txt",
        "http://user@127.0.0.1:{port}/robots.txt",
    ],
)
def test_does_not_follow_a_redirect_out_of_the_origin(location: str) -> None:
    def redirect(exchange: Exchange) -> None:
        port = exchange.request.headers["Host"].rpartition(":")[2]
        redirect_to(location.format(port=port, other_port=other.port))(exchange)

    with serving(robots_response()) as other:
        net = loopback_net({"other.test": ("127.0.0.1",)})
        with site({"/robots.txt": redirect}) as server, pytest.raises(RobotsUnavailable) as error:
            new_policy(net=net).is_allowed(server.url("/page"), retrier=new_retrier())

    assert error.value.detail == "同じオリジンの外への転送"
    assert error.value.failure_kind is None
    assert (len(server.requests), other.num_connections) == (1, 0)


@pytest.mark.parametrize(
    "location",
    [
        "/static/robots.txt?token=S3CRET",
        "/static/robots.txt;password=S3CRET",
        "/static/robots.txt?a=1;jsessionid=S3CRET",
    ],
)
def test_does_not_follow_a_redirect_to_a_url_with_a_secret(location: str, caplog) -> None:
    caplog.set_level(logging.DEBUG)
    table = {"/robots.txt": redirect_to(location), location: robots_response(DENY_PRIVATE)}

    with site(table) as server, pytest.raises(RobotsUnavailable) as error:
        new_policy().is_allowed(server.url("/page"), retrier=new_retrier())

    assert requested_paths(server) == ["/robots.txt"]
    assert error.value.detail == "秘密情報を含みうる URL への転送"
    assert error.value.failure_kind is None
    assert "S3CRET" not in caplog.text


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def monotonic(self) -> float:
        return self.now

    def sleep(self, secs: float) -> None:
        self.now += secs


@pytest.mark.parametrize(
    ("directive", "expected_wait_secs"),
    [(b"Crawl-delay: 7\n", 7.0), (b"Crawl-delay: 600\n", 30.0), (b"", 1.0)],
)
def test_applies_crawl_delay_from_the_next_request(
    directive: bytes, expected_wait_secs: float
) -> None:
    clock = FakeClock()
    pacer = new_pacer(interval_secs=1.0, monotonic=clock.monotonic, sleep=clock.sleep)
    body = b"User-agent: Loreley-Crawler\n" + directive + b"Disallow: /private\n"

    with site({"/robots.txt": robots_response(body)}) as server:
        url = server.url("/page")
        new_policy(pacer=pacer).is_allowed(url)
        started_at = clock.now
        pacer.wait(to_request_target(url).origin)

    assert clock.now - started_at == expected_wait_secs


def test_neither_fetches_nor_follows_anything_when_robots_are_ignored() -> None:
    headers = ("X-Robots-Tag: none",)
    with site({"/page": robots_response(headers=headers)}) as server:
        policy = new_policy(obey=False)
        assert policy.is_allowed(server.url("/private"), retrier=new_retrier())
        head = fetch(new_transport(), server.url("/page")).head
        directives = policy.page_directives(head, RobotsDirectives(noindex=True, nofollow=True))

    assert directives == RobotsDirectives()
    assert requested_paths(server) == ["/page"]


def test_combines_the_headers_of_a_page_with_its_meta_robots() -> None:
    # 1 つ目のヘッダの UA 名は、2 つ目のヘッダに効かない。
    headers = ("X-Robots-Tag: googlebot: nofollow", "X-Robots-Tag: noindex")
    with site({"/page": robots_response(headers=headers)}) as server:
        head = fetch(new_transport(), server.url("/page")).head

    policy = new_policy()
    assert policy.page_directives(head) == RobotsDirectives(noindex=True)
    assert policy.page_directives(head, RobotsDirectives(nofollow=True)) == RobotsDirectives(
        noindex=True, nofollow=True
    )


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ([], RobotsDirectives()),
        (["noindex"], RobotsDirectives(noindex=True)),
        (["NoFollow"], RobotsDirectives(nofollow=True)),
        (["none"], RobotsDirectives(noindex=True, nofollow=True)),
        (["noindex, nofollow"], RobotsDirectives(noindex=True, nofollow=True)),
        (["noarchive, max-snippet: 10"], RobotsDirectives()),
        (["loreley-crawler: noindex"], RobotsDirectives(noindex=True)),
        (["Loreley-Crawler : noindex, nofollow"], RobotsDirectives(noindex=True, nofollow=True)),
        (["googlebot: noindex, nofollow"], RobotsDirectives()),
        (["crawler: none"], RobotsDirectives()),
        (["noindex, googlebot: nofollow"], RobotsDirectives(noindex=True)),
        (["googlebot: noindex, loreley-crawler: nofollow"], RobotsDirectives(nofollow=True)),
        (["googlebot: noindex", "nofollow"], RobotsDirectives(nofollow=True)),
        (["unavailable_after: 25 Jun 2010 15:00:00 PST, noindex"], RobotsDirectives(noindex=True)),
        (
            ["unavailable_after: Thu, 25 Jun 2010 15:00:00 GMT, noindex"],
            RobotsDirectives(noindex=True),
        ),
        (["max-image-preview: large, noindex"], RobotsDirectives(noindex=True)),
    ],
)
def test_parses_x_robots_tag(values: list[str], expected: RobotsDirectives) -> None:
    assert parse_x_robots_tag(values) == expected


def test_passes_an_interruption_through() -> None:
    with site({}) as server, pytest.raises(ConnectorInterrupted):
        new_policy(pacer=new_pacer(interrupt=lambda: True)).is_allowed(server.url("/page"))

    assert server.requests == []


@pytest.mark.parametrize(
    ("url", "host", "port", "request_target"),
    [
        ("http://a.example/", "a.example", 80, "/"),
        ("https://a.example:8443/docs/p;v=1?q=%20", "a.example", 8443, "/docs/p;v=1?q=%20"),
        ("https://[fd00::1]/x", "fd00::1", 443, "/x"),
    ],
)
def test_builds_a_request_target(url: str, host: str, port: int, request_target: str) -> None:
    target = to_request_target(url)

    assert (target.url, target.host, target.port, target.request_target) == (
        url,
        host,
        port,
        request_target,
    )
