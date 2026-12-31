"""列挙中のページのスキップ(Web 設計書 6.1・6.3・6.9・8.2・13.1)。

起点の失敗と Crawler の側の障害がスキップに化けないこと、安全の判定を迂回しないことも確かめる。
"""

import errno
import logging
import socket
import threading

import pytest

from loreley_crawler.connectors.interface import (
    ConnectorError,
    ConnectorInterrupted,
    EnumerationSession,
    EnumerationSkip,
    EnumerationSkipReason,
    ErrorCategory,
    ErrorScope,
)
from loreley_crawler.connectors.web import WebConnectorType, transport
from loreley_crawler.connectors.web.address_guard import (
    AddressGuard,
    PendingDnsThreads,
    ResolutionFailed,
    WebNet,
)
from loreley_crawler.connectors.web.pacing import Pacer
from loreley_crawler.connectors.web.retry import FailureKind, TransportError
from tests.connectors.web.site_support import (
    HOST,
    create_connector,
    drain_all,
    enumerate_paths,
    enumeration_failure,
    error_status,
    html,
    in_turn,
    paths_of,
    redirect,
    reply,
    site,
    web_log_messages,
)
from tests.connectors.web.transport_support import (
    follow_any,
    loopback_net,
    read_all,
    resolver,
    short_settings,
    target,
)
from tests.fakes.session_stream import Completed, open_stream

R = EnumerationSkipReason
OTHER_HOST = "other.test"

UNAVAILABLE = error_status("503 Service Unavailable")
FORBIDDEN = error_status("403 Forbidden")
SERVER_ERROR = error_status("500 Internal Server Error")


def skips_of(web, **config) -> list[EnumerationSkip]:
    _, skips, terminal = drain_all(open_stream(create_connector(web, **config)))
    assert isinstance(terminal, Completed), terminal
    return skips


def consecutive_counts(skips: list[EnumerationSkip]) -> list[int]:
    return [skip.consecutive_count for skip in skips]


# --- 継続 ------------------------------------------------------------------------------------


def test_the_links_of_a_skipped_page_are_not_followed() -> None:
    broken = html("/only-from-broken", head="<b>" * 300)
    pages = {"/": html("/a", "/b"), "/a": broken, "/b": html(), "/only-from-broken": html()}
    with site(pages) as web:
        refs, [skip], terminal = drain_all(open_stream(create_connector(web)))

    assert (skip.reason, terminal) == (R.UNPARSABLE, Completed())
    assert paths_of(web, refs) == ["/", "/b"]
    assert web.requested_paths == ["/", "/a", "/b"]


# --- 起点の失敗は、スキップにしない ------------------------------------------------------------


@pytest.mark.parametrize(
    ("page", "category"),
    [
        (SERVER_ERROR, ErrorCategory.SOURCE_UNREACHABLE),
        (UNAVAILABLE, ErrorCategory.SOURCE_UNREACHABLE),
        (FORBIDDEN, ErrorCategory.SOURCE_ACCESS_DENIED),
        (error_status("404 Not Found"), ErrorCategory.SOURCE_NOT_FOUND),
        (error_status("304 Not Modified"), ErrorCategory.SOURCE_UNREACHABLE),
        (redirect("http://elsewhere.example/x"), ErrorCategory.SOURCE_UNREACHABLE),
        (redirect("/s2"), ErrorCategory.SOURCE_UNREACHABLE),
        (lambda _exchange: None, ErrorCategory.SOURCE_UNREACHABLE),
        (
            reply(b"<html>", headers=("Content-Encoding: br",)),
            ErrorCategory.SOURCE_UNREACHABLE,
        ),
        (html(head="<b>" * 300), ErrorCategory.SOURCE_UNREACHABLE),
    ],
)
def test_the_failure_of_any_start_url_fails_the_enumeration(page, category: ErrorCategory) -> None:
    with site({"/s1": html(), "/s2": page}) as web:
        connector = create_connector(web, "/s1", "/s2", include_prefixes=[web.url("/")])
        refs, skips, terminal = drain_all(open_stream(connector))

    assert paths_of(web, refs) == ["/s1"]
    assert skips == []
    assert terminal.category is category
    assert "start_urls[1]" in terminal.message


# --- 再試行 ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("page", "num_requests"),
    [
        (UNAVAILABLE, 3),
        (FORBIDDEN, 1),
        (SERVER_ERROR, 1),
        (redirect("http://elsewhere.example/x"), 1),
    ],
    ids=["503", "403", "500", "out-of-scope"],
)
def test_only_temporary_failures_are_retried_before_the_skip(page, num_requests: int) -> None:
    with site({"/": html("/a"), "/a": page}) as web:
        [_] = skips_of(web)

    assert web.requested_paths.count("/a") == num_requests


def test_after_the_retry_budget_the_pages_are_skipped_without_retrying() -> None:
    pages = {"/": html("/a", "/b", "/c"), "/a": UNAVAILABLE, "/b": UNAVAILABLE, "/c": html()}
    with site(pages) as web:
        connector = create_connector(web, settings={"enumeration_retry_budget": 2})
        refs, skips, terminal = drain_all(open_stream(connector))

    assert terminal == Completed()
    assert paths_of(web, refs) == ["/", "/c"]
    assert [skip.reason for skip in skips] == [R.UNREACHABLE, R.UNREACHABLE]
    assert web.requested_paths == ["/", "/a", "/a", "/a", "/b", "/c"]


# --- robots.txt ------------------------------------------------------------------------------


def test_no_page_is_requested_while_its_robots_txt_is_unavailable() -> None:
    other_robots = in_turn(UNAVAILABLE, UNAVAILABLE, UNAVAILABLE, reply("", content_type=None))

    def robots_of(exchange) -> None:
        is_other = exchange.request.headers["Host"].startswith(OTHER_HOST)
        (other_robots if is_other else error_status("404 Not Found"))(exchange)

    with site({"/robots.txt": robots_of, "/x": html(), "/y": html()}) as web:
        other_x, other_y = web.url("/x", host=OTHER_HOST), web.url("/y", host=OTHER_HOST)
        web.pages["/"] = html(other_x, other_y)
        include = [web.url("/"), web.url("/", host=OTHER_HOST)]
        refs, [skip], terminal = drain_all(
            open_stream(create_connector(web, include_prefixes=include))
        )

    assert terminal == Completed()
    assert (skip.reason, skip.display_name) == (R.ROBOTS_UNAVAILABLE, other_x)
    # 取得の失敗は保持しないので、直った後の URL は取り込める。
    assert [ref.external_id for ref in refs] == [web.url("/"), other_y]
    assert web.requested_paths == ["/", "/y"]


@pytest.mark.parametrize(
    ("robots_of_other", "expected_truncation"),
    [(SERVER_ERROR, None), (reply("", content_type=None), 2)],
    ids=["unavailable-and-not-counted", "available-and-counted"],
)
def test_a_url_left_unrequested_by_its_robots_txt_does_not_count_against_max_pages(
    robots_of_other, expected_truncation: int | None
) -> None:
    def robots_of(exchange) -> None:
        is_other = exchange.request.headers["Host"].startswith(OTHER_HOST)
        (robots_of_other if is_other else error_status("404 Not Found"))(exchange)

    with site({"/robots.txt": robots_of, "/x": html(), "/b": html()}) as web:
        web.pages["/"] = html(web.url("/x", host=OTHER_HOST), "/b")
        include = [web.url("/"), web.url("/", host=OTHER_HOST)]
        connector = create_connector(web, include_prefixes=include, max_pages=2)
        _, _, terminal = drain_all(open_stream(connector))

    assert terminal == Completed(truncated_at_page_limit=expected_truncation)


def test_a_requested_url_counts_even_if_its_redirect_targets_robots_txt_is_unavailable() -> None:
    def robots_of(exchange) -> None:
        is_other = exchange.request.headers["Host"].startswith(OTHER_HOST)
        (SERVER_ERROR if is_other else error_status("404 Not Found"))(exchange)

    with site({"/robots.txt": robots_of, "/": html("/a", "/b"), "/b": html()}) as web:
        web.pages["/a"] = redirect(web.url("/x", host=OTHER_HOST))
        include = [web.url("/"), web.url("/", host=OTHER_HOST)]
        connector = create_connector(web, include_prefixes=include, max_pages=2)
        _, [skip], terminal = drain_all(open_stream(connector))

    assert skip.reason is R.ROBOTS_UNAVAILABLE
    assert terminal == Completed(truncated_at_page_limit=2)
    assert web.requested_paths == ["/", "/a"]


# --- 連続の件数 ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "readable",
    [
        html(),
        error_status("404 Not Found"),
        error_status("410 Gone"),
        error_status("204 No Content"),
        html(head='<meta name="robots" content="noindex">'),
        reply(b"GIF89a", content_type="image/gif"),
    ],
    ids=["document", "404", "410", "204", "noindex", "other-mime"],
)
def test_a_readable_response_resets_the_consecutive_count(readable) -> None:
    pages = {
        "/": html("/a", "/b", "/ok", "/c"),
        "/a": FORBIDDEN,
        "/b": FORBIDDEN,
        "/ok": readable,
        "/c": FORBIDDEN,
    }
    with site(pages) as web:
        skips = skips_of(web)

    assert consecutive_counts(skips) == [1, 2, 1]


@pytest.mark.parametrize(
    "unknown",
    [error_status("400 Bad Request"), redirect("/private/x")],
    ids=["other-client-error", "robots-denied"],
)
def test_a_response_that_tells_nothing_keeps_the_consecutive_count(unknown) -> None:
    pages = {
        "/robots.txt": reply("User-agent: *\nDisallow: /private\n", content_type="text/plain"),
        "/": html("/a", "/unknown", "/b"),
        "/a": FORBIDDEN,
        "/unknown": unknown,
        "/b": FORBIDDEN,
    }
    with site(pages) as web:
        skips = skips_of(web)

    assert consecutive_counts(skips) == [1, 2]


# --- 同じ失敗ページへの転送 ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("error_page", "reason"),
    [
        (SERVER_ERROR, R.UNREACHABLE),
        (FORBIDDEN, R.ACCESS_DENIED),
        (html(head="<b>" * 300), R.UNPARSABLE),
    ],
    ids=["500", "403", "unparsable"],
)
def test_redirects_to_a_page_already_skipped_are_skipped_for_the_same_reason(
    error_page, reason: EnumerationSkipReason
) -> None:
    pages = {
        "/": html("/a", "/b", "/c"),
        "/a": redirect("/error"),
        "/b": redirect("/error"),
        "/c": redirect("/error"),
        # 後で直っても、この列挙の間は同じ扱いにする。
        "/error": in_turn(error_page, html()),
    }
    with site(pages) as web:
        refs, skips, terminal = drain_all(open_stream(create_connector(web)))

    assert terminal == Completed()
    assert paths_of(web, refs) == ["/"]
    assert [skip.reason for skip in skips] == [reason] * 3
    assert consecutive_counts(skips) == [1, 2, 3]
    assert [skip.display_name for skip in skips] == [web.url(path) for path in ("/a", "/b", "/c")]
    assert skips[1].message.endswith(web.url("/b"))
    assert web.requested_paths == ["/", "/a", "/error", "/b", "/error", "/c", "/error"]


def test_a_skipped_redirect_target_found_as_a_link_is_not_requested_or_counted() -> None:
    pages = {
        "/": html("/a", "/links"),
        "/a": redirect("/error"),
        "/links": html("/error"),
        "/error": SERVER_ERROR,
    }
    with site(pages) as web:
        skips = skips_of(web)

    assert len(skips) == 1
    assert web.requested_paths == ["/", "/a", "/error", "/links"]


@pytest.mark.parametrize("target_page", [html(), error_status("404 Not Found")])
def test_a_redirect_to_a_page_already_judged_is_not_a_skip_and_resets_the_count(
    target_page,
) -> None:
    pages = {
        "/": html("/target", "/x", "/moved", "/y"),
        "/target": target_page,
        "/x": FORBIDDEN,
        "/moved": redirect("/target"),
        "/y": FORBIDDEN,
    }
    with site(pages) as web:
        skips = skips_of(web)

    assert consecutive_counts(skips) == [1, 1]


def test_a_judged_page_that_starts_failing_is_skipped_for_each_redirect_to_it() -> None:
    pages = {
        "/": html("/target", "/a", "/b"),
        "/target": in_turn(html(), UNAVAILABLE, UNAVAILABLE, UNAVAILABLE, FORBIDDEN),
        "/a": redirect("/target"),
        "/b": redirect("/target"),
    }
    with site(pages) as web:
        skips = skips_of(web)

    assert [skip.reason for skip in skips] == [R.UNREACHABLE, R.ACCESS_DENIED]
    assert consecutive_counts(skips) == [1, 2]
    assert [skip.display_name for skip in skips] == [web.url("/a"), web.url("/b")]


def test_a_judged_page_that_starts_returning_another_4xx_keeps_the_count() -> None:
    pages = {
        "/": html("/target", "/x", "/moved", "/y"),
        "/target": in_turn(html(), error_status("400 Bad Request")),
        "/x": FORBIDDEN,
        "/moved": redirect("/target"),
        "/y": FORBIDDEN,
    }
    with site(pages) as web:
        skips = skips_of(web)

    assert consecutive_counts(skips) == [1, 2]


def test_a_start_url_redirected_to_a_judged_page_that_starts_failing_fails() -> None:
    pages = {
        "/target": in_turn(html(), FORBIDDEN),
        "/second": redirect("/target"),
    }
    with site(pages) as web:
        connector = create_connector(web, start_urls=[web.url("/target"), web.url("/second")])
        error = enumeration_failure(connector)

    assert error.category is ErrorCategory.SOURCE_ACCESS_DENIED


# --- Crawler の側の障害は、列挙の失敗 ----------------------------------------------------------


def fail_connections_to(monkeypatch: pytest.MonkeyPatch, host: str, code: int) -> list[str]:
    """`host` へのソケットの接続を `OSError(code)` にする。返り値は、試した接続の記録。"""
    attempts: list[str] = []
    connect = transport._PinnedConnection._connect_to

    def failing_connect(connection, address, wait_secs: float):
        if connection.host != host:
            return connect(connection, address, wait_secs)
        attempts.append(str(address))
        raise OSError(code, "SECRET message")

    monkeypatch.setattr(transport._PinnedConnection, "_connect_to", failing_connect)
    return attempts


def enumerate_with_a_link_to_the_other_host(obey_robots: bool):
    with site({"/b": html()}) as web:
        web.pages["/"] = html(web.url("/x", host=OTHER_HOST), "/b")
        include = [web.url("/"), web.url("/", host=OTHER_HOST)]
        connector = create_connector(web, include_prefixes=include, obey_robots=obey_robots)
        return drain_all(open_stream(connector))


@pytest.mark.parametrize("obey_robots", [True, False], ids=["at-robots-txt", "at-the-page"])
@pytest.mark.parametrize("code", [errno.EMFILE, errno.ENFILE, errno.ENOMEM])
def test_running_out_of_resources_fails_the_enumeration(
    code: int, obey_robots: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    attempts = fail_connections_to(monkeypatch, OTHER_HOST, code)

    _, skips, terminal = enumerate_with_a_link_to_the_other_host(obey_robots)

    assert skips == []
    assert (terminal.category, terminal.scope) == (
        ErrorCategory.CONNECTOR_INTERNAL_ERROR,
        ErrorScope.SOURCE,
    )
    assert terminal.message.startswith("Crawler の資源が不足している(")
    assert errno.errorcode[code] in terminal.message
    assert "SECRET" not in terminal.message
    assert len(attempts) == 3


def test_a_refused_connection_is_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    fail_connections_to(monkeypatch, OTHER_HOST, errno.ECONNREFUSED)

    _, [skip], terminal = enumerate_with_a_link_to_the_other_host(obey_robots=False)

    assert (skip.reason, terminal) == (R.UNREACHABLE, Completed())


def test_running_out_of_resources_at_a_start_url_is_a_failure_of_the_start_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fail_connections_to(monkeypatch, HOST, errno.EMFILE)
    with site({"/": html()}) as web:
        failure = enumeration_failure(create_connector(web))

    assert failure.category is ErrorCategory.SOURCE_UNREACHABLE


def test_a_retry_that_finds_free_resources_continues(monkeypatch: pytest.MonkeyPatch) -> None:
    connect = transport._PinnedConnection._connect_to
    failures = [OSError(errno.EMFILE, "x")]

    def connect_after_one_failure(connection, address, wait_secs: float):
        if failures:
            raise failures.pop()
        return connect(connection, address, wait_secs)

    monkeypatch.setattr(transport._PinnedConnection, "_connect_to", connect_after_one_failure)
    with site({"/": html()}) as web:
        found = enumerate_paths(web, create_connector(web, obey_robots=False))

    assert found == ["/"]


def test_a_shortage_on_the_first_address_is_not_hidden_by_the_next_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempts: list[str] = []

    def failing_connect(_connection, address, _wait_secs: float):
        attempts.append(str(address))
        if len(attempts) == 1:
            raise OSError(errno.EMFILE, "x")
        raise TimeoutError

    monkeypatch.setattr(transport._PinnedConnection, "_connect_to", failing_connect)
    client = transport.Transport(
        short_settings(),
        pacer=Pacer(0, crawl_delay_max_secs=30, retry_after_max_secs=120),
        net=loopback_net({"multi.test": ("127.0.0.1", "127.0.0.2")}),
    )

    with pytest.raises(TransportError) as error:
        client.request(target("http://multi.test/"), follow=follow_any, body_policy=read_all)

    assert error.value.kind is FailureKind.RESOURCE_EXHAUSTED
    assert attempts == ["127.0.0.1"]


def resolution_failure(net: WebNet, **settings: object) -> ResolutionFailed:
    guard = AddressGuard(short_settings(**settings), net)
    with pytest.raises(ResolutionFailed) as failure:
        guard.resolve(HOST, 80, remaining_secs=5)
    return failure.value


def raising_net(error: Exception) -> WebNet:
    def resolve(_host: str, _port: int) -> list:
        raise error

    return WebNet(resolve=resolve, pending_dns_threads=PendingDnsThreads())


@pytest.mark.parametrize(
    ("error", "is_shortage"),
    [
        (socket.gaierror(socket.EAI_MEMORY, "x"), True),
        (MemoryError(), True),
        (OSError(errno.EMFILE, "x"), True),
        (OSError(errno.ENOMEM, "x"), True),
        (socket.gaierror(socket.EAI_NONAME, "x"), False),
        # `gaierror` の番号は `EAI_*` で、OS の errno と重なっても資源の不足ではない。
        (socket.gaierror(errno.EMFILE, "x"), False),
        (OSError(errno.ECONNREFUSED, "x"), False),
    ],
)
def test_tells_a_shortage_from_a_failed_name_resolution(
    error: Exception, is_shortage: bool
) -> None:
    assert resolution_failure(raising_net(error)).is_resource_exhausted is is_shortage


def test_too_many_pending_dns_threads_is_a_shortage() -> None:
    pending = PendingDnsThreads()
    assert pending.try_add(limit=1)
    net = WebNet(resolve=resolver({}), pending_dns_threads=pending)

    assert resolution_failure(net, max_pending_dns_threads=1).is_resource_exhausted


def test_a_dns_thread_that_cannot_start_is_a_shortage(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_to_start(_thread) -> None:
        raise RuntimeError("can't start new thread")

    monkeypatch.setattr(threading.Thread, "start", fail_to_start)
    net = WebNet(resolve=resolver({}), pending_dns_threads=PendingDnsThreads())

    assert resolution_failure(net).is_resource_exhausted


def test_a_shortage_while_resolving_a_linked_host_fails_the_enumeration() -> None:
    resolve_known = resolver({HOST: ("127.0.0.1",)})

    def resolve(host: str, port: int) -> list:
        if host == OTHER_HOST:
            raise socket.gaierror(socket.EAI_MEMORY, "x")
        return resolve_known(host, port)

    net = WebNet(resolve=resolve, allow_loopback=True, pending_dns_threads=PendingDnsThreads())
    web_type = WebConnectorType(short_settings(), net, sleep=lambda _secs: None)
    with site({"/": html()}) as web:
        web.pages["/"] = html(web.url("/x", host=OTHER_HOST))
        include = [web.url("/"), web.url("/", host=OTHER_HOST)]
        config = {"start_urls": [web.url("/")], "include_prefixes": include}
        _, skips, terminal = drain_all(open_stream(web_type.create("src-web", config)))

    assert skips == []
    assert terminal.category is ErrorCategory.CONNECTOR_INTERNAL_ERROR


# --- 捕まえないもの --------------------------------------------------------------------------


def test_an_interruption_while_waiting_to_retry_is_not_a_skip() -> None:
    interrupted: list[bool] = []
    with site({"/": html("/a"), "/a": UNAVAILABLE}) as web:

        def cancel_after_the_failed_request(_secs: float) -> None:
            if "/a" in web.requested_paths:
                interrupted.append(True)

        connector = create_connector(
            web, interrupt=lambda: bool(interrupted), sleep=cancel_after_the_failed_request
        )
        stream = open_stream(connector)
        stream.next()

        with pytest.raises(ConnectorInterrupted):
            stream.next()

    assert web.requested_paths == ["/", "/a"]


def test_an_unexpected_exception_while_judging_a_page_is_not_a_skip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(*_args: object, **_kwargs: object) -> None:
        raise KeyError("boom")

    with site({"/": html("/a"), "/a": html()}) as web:
        stream = open_stream(create_connector(web))
        stream.next()
        monkeypatch.setattr("loreley_crawler.connectors.web.enumeration.build_document", broken)

        with pytest.raises(KeyError):
            stream.next()
        with pytest.raises(KeyError):
            stream.next()


# --- 漏洩しないこと・ログ ----------------------------------------------------------------------


def test_a_skip_does_not_carry_secrets() -> None:
    path = "/a;v=SECRET1?q=SECRET2"
    page = reply("SECRET3", status="403 Forbidden", content_type="text/plain")
    with site({"/": html(path), path: page}) as web:
        [skip] = skips_of(web)

    assert "SECRET" not in skip.message
    assert "SECRET" not in skip.display_name


def test_the_summary_counts_the_skipped_pages(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    with site({"/": html("/a", "/b"), "/a": FORBIDDEN, "/b": SERVER_ERROR}) as web:
        drain_all(open_stream(create_connector(web)))

    [summary] = [
        message
        for message in web_log_messages(caplog.records)
        if message.startswith("列挙を終えた")
    ]
    assert "404・410=0 エラーでスキップ=2 認証値で範囲外=" in summary
    assert web_log_messages(caplog.records, logging.WARNING) == []


# --- 再試行と、起点の確認 ---------------------------------------------------------------------


def open_session(web, *, resumed: bool = False) -> EnumerationSession:
    connector = create_connector(web)
    return connector.open_enumeration(find_visited=lambda _key: None, resumed=resumed)


def test_a_skip_of_a_retried_url_is_marked_and_does_not_count() -> None:
    pages = {"/": html(), "/a": FORBIDDEN, "/b": FORBIDDEN, "/c": FORBIDDEN}
    with site(pages) as web:
        session = open_session(web)

        def skip_of(path: str, *, is_retry: bool) -> tuple[int, bool]:
            items = session.explore(web.url(path), is_retry=is_retry)
            (skip,) = [item for item in items if isinstance(item, EnumerationSkip)]
            return skip.consecutive_count, skip.is_retry

        assert skip_of("/a", is_retry=True) == (0, True)
        assert skip_of("/b", is_retry=False) == (1, False)
        assert skip_of("/c", is_retry=True) == (1, True)


def test_the_source_check_retries_after_the_enumeration_budget_is_used_up() -> None:
    with site({"/": html("/a"), "/a": UNAVAILABLE}) as web:
        connector = create_connector(web, settings={"enumeration_retry_budget": 1})
        session = connector.open_enumeration(find_visited=lambda _key: None, resumed=False)
        list(session.explore(web.url("/a"), is_retry=False))
        web.pages["/"] = in_turn(UNAVAILABLE, html())

        session.ensure_source_available()

    assert web.requested_paths == ["/a", "/a", "/", "/"]


def test_the_source_check_requests_only_the_start_urls() -> None:
    with site({"/": html("/a"), "/a": html()}) as web:
        session = open_session(web)

        session.ensure_source_available()

    assert web.requested_paths == ["/"]


@pytest.mark.parametrize(
    "broken",
    [SERVER_ERROR, FORBIDDEN, error_status("404 Not Found"), redirect("http://other.invalid/")],
    ids=["500", "403", "404", "out-of-scope"],
)
def test_a_failing_start_url_fails_the_source_check_and_the_resumed_enumeration(broken) -> None:
    with site({"/": broken}) as web:
        session = open_session(web)

        with pytest.raises(ConnectorError):
            session.ensure_source_available()
        with pytest.raises(ConnectorError):
            open_session(web, resumed=True)


def test_a_start_url_denied_by_robots_fails_the_source_check() -> None:
    denying = reply("User-agent: *\nDisallow: /\n", content_type="text/plain")
    with site({"/robots.txt": denying, "/": html()}) as web:
        session = open_session(web)

        with pytest.raises(ConnectorError):
            session.ensure_source_available()
