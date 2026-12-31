"""`WebConnector` の取得・中断・`close`(Web 設計書 6.6・8.3・9.6・11.3・11.5・13.1)。"""

import gzip
import logging

import pytest

from loreley_crawler.connectors.interface import (
    ConnectorError,
    ConnectorInterrupted,
    DocumentRef,
    ErrorCategory,
    ErrorScope,
)
from loreley_crawler.connectors.web import WebConnectorType, WebNet
from loreley_crawler.connectors.web.address_guard import PendingDnsThreads
from tests.connectors.web.site_support import (
    HOST,
    REFUSED_REDIRECT_TARGETS,
    Site,
    connector_type,
    create_connector,
    drain,
    error_status,
    html,
    in_turn,
    redirect,
    reply,
    site,
    web_log_messages,
)
from tests.connectors.web.transport_support import resolver
from tests.fakes.session_stream import open_stream

C = ErrorCategory
MAX_BYTES = 10_000


def ref_to(web: Site, path: str) -> DocumentRef:
    return DocumentRef(web.url(path), web.url(path))


def fetch_error(web: Site, path: str = "/doc", *, max_bytes: int = MAX_BYTES, **config: object):
    connector = create_connector(web, **config)
    with pytest.raises(ConnectorError) as exc_info:
        connector.fetch(ref_to(web, path), max_bytes)
    assert exc_info.value.scope is ErrorScope.DOCUMENT
    return exc_info.value


def plain(body: str | bytes, *, headers: tuple[str, ...] = (), content_length: bool = True):
    return reply(body, content_type="text/plain", headers=headers, content_length=content_length)


# --- 保持した内容(6.6) ------------------------------------------------------------------------


def test_fetches_cached_html_without_a_request_once_and_then_refetches() -> None:
    page = html(
        head="<title>Title</title>", headers=("Last-Modified: Tue, 01 Dec 2026 00:00:00 GMT",)
    )
    with site({"/": page}) as web:
        connector = create_connector(web)
        refs, _ = drain(open_stream(connector))
        requested_by_enumeration = len(web.requested_paths)

        first = connector.fetch(refs[0], MAX_BYTES)
        requested_by_first_fetch = len(web.requested_paths)
        second = connector.fetch(refs[0], MAX_BYTES)

    assert requested_by_enumeration == requested_by_first_fetch == 1
    assert len(web.requested_paths) == 2
    assert first == second
    assert first.metadata.title == "Title"
    assert first.metadata.url == refs[0].external_id
    assert first.metadata.source_updated_at is not None
    assert refs[0].size_hint == len(first.content)


def test_the_limit_applies_to_cached_content() -> None:
    with site({"/": html()}) as web:
        connector = create_connector(web)
        refs, _ = drain(open_stream(connector))

        with pytest.raises(ConnectorError) as exc_info:
            connector.fetch(refs[0], 5)

    assert exc_info.value.category is C.OVERSIZE


def test_content_over_the_cache_limit_is_fetched_again_and_has_no_size_hint() -> None:
    with site({"/": html()}) as web:
        connector = create_connector(web, settings={"content_cache_max_bytes": 1})
        refs, _ = drain(open_stream(connector))
        connector.fetch(refs[0], MAX_BYTES)

    assert refs[0].size_hint is None
    assert web.requested_paths == ["/", "/"]


def test_enumerating_again_drops_the_cached_content() -> None:
    with site({"/": html()}) as web:
        connector = create_connector(web)
        refs, _ = drain(open_stream(connector))

        open_stream(connector)
        connector.fetch(refs[0], MAX_BYTES)

    assert web.requested_paths == ["/", "/"]


def test_a_redirected_page_is_served_from_the_cache_under_its_final_url() -> None:
    pages = {"/": html("/old"), "/old": redirect("/new"), "/new": html()}
    with site(pages) as web:
        connector = create_connector(web)
        refs, _ = drain(open_stream(connector))
        requested_by_enumeration = list(web.requested_paths)

        document = connector.fetch(refs[1], MAX_BYTES)

    assert document.metadata.url == web.url("/new")
    assert web.requested_paths == requested_by_enumeration == ["/", "/old", "/new"]


# --- 8.3 の表 ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("page", "category"),
    [
        (error_status("404 Not Found"), C.FETCH_NOT_FOUND),
        (error_status("410 Gone"), C.FETCH_NOT_FOUND),
        (error_status("400 Bad Request"), C.FETCH_NOT_FOUND),
        (error_status("401 Unauthorized"), C.FETCH_PERMISSION_DENIED),
        (error_status("403 Forbidden"), C.FETCH_PERMISSION_DENIED),
        (error_status("408 Request Timeout"), C.FETCH_TRANSIENT),
        (error_status("429 Too Many Requests"), C.FETCH_TRANSIENT),
        (error_status("500 Internal Server Error"), C.FETCH_TRANSIENT),
        (error_status("503 Service Unavailable"), C.FETCH_TRANSIENT),
        (error_status("204 No Content"), C.FETCH_TRANSIENT),
        (redirect("/doc"), C.FETCH_NOT_FOUND),
        (redirect("http://elsewhere.example/x"), C.FETCH_NOT_FOUND),
        (reply(b"abc", headers=("Content-Encoding: br",)), C.FETCH_TRANSIENT),
        (plain(b"abc", headers=("Content-Length: 9",), content_length=False), C.FETCH_TRANSIENT),
    ],
)
def test_a_fetch_that_fails_is_classified_and_not_retried(page, category: ErrorCategory) -> None:
    with site({"/doc": page}) as web:
        error = fetch_error(web)

    assert error.category is category
    assert web.requested_paths == ["/doc"]


def test_a_redirect_to_another_document_is_not_found_whatever_its_size() -> None:
    with site({"/doc": redirect("/other"), "/other": plain("x" * 100)}) as web:
        error = fetch_error(web, max_bytes=10)

    assert error.category is C.FETCH_NOT_FOUND
    assert web.requested_paths == ["/doc", "/other"]


def test_a_redirect_to_the_login_page_is_permission_denied() -> None:
    with site({"/doc": redirect("/login")}) as web:
        error = fetch_error(web, login_url_prefixes=[web.url("/login")])

    assert error.category is C.FETCH_PERMISSION_DENIED
    assert web.requested_paths == ["/doc"]


@pytest.mark.parametrize("target", REFUSED_REDIRECT_TARGETS)
def test_a_redirect_to_a_url_excluded_by_the_scope_rules_is_not_followed(
    target: str, caplog
) -> None:
    caplog.set_level(logging.DEBUG)
    with site({"/doc": redirect(target), target: plain("x")}) as web:
        error = fetch_error(web, exclude_prefixes=[web.url("/docs/skip/")])

    assert error.category is C.FETCH_NOT_FOUND
    assert web.requested_paths == ["/doc"]
    assert "S3CRET" not in error.message
    assert "S3CRET" not in caplog.text


@pytest.mark.parametrize(
    ("page", "requested"), [(plain("x"), []), (redirect("/private"), ["/doc"])]
)
def test_a_document_robots_disallows_is_not_found(page, requested: list[str]) -> None:
    disallowed = "/private" if requested else "/doc"
    robots = plain(f"User-agent: *\nDisallow: {disallowed}\n")
    with site({"/robots.txt": robots, "/doc": page}) as web:
        error = fetch_error(web)

    assert error.category is C.FETCH_NOT_FOUND
    assert web.requested_paths == requested


def test_an_unavailable_robots_txt_is_transient_for_a_fetch() -> None:
    robots = error_status("500 Internal Server Error")
    with site({"/robots.txt": robots, "/doc": plain("x")}) as web:
        error = fetch_error(web)

    assert error.category is C.FETCH_TRANSIENT
    assert web.all_requested_paths == ["/robots.txt"]


def test_a_refused_address_is_transient_for_a_fetch() -> None:
    # ループバックを許さない通信の部品。接続する前に拒否される。
    net = WebNet(resolver({HOST: ("127.0.0.1",)}), pending_dns_threads=PendingDnsThreads())
    with site({"/doc": plain("x")}) as web:
        web_type = WebConnectorType(net=net, sleep=lambda _secs: None)
        connector = web_type.create("src-web", {"start_urls": [web.url("/")]})
        with pytest.raises(ConnectorError) as exc_info:
            connector.fetch(ref_to(web, "/doc"), MAX_BYTES)

    assert exc_info.value.category is C.FETCH_TRANSIENT
    assert web.all_requested_paths == []


NOINDEX_PAGES = [
    html(head='<meta name="robots" content="noindex">'),
    html(head='<meta name="loreley-crawler" content="none">'),
    html(headers=("X-Robots-Tag: noindex",)),
    reply(b"%PDF", content_type="application/pdf", headers=("X-Robots-Tag: noindex",)),
]
NOINDEX_IDS = ["meta", "meta-for-the-crawler", "header", "header-of-pdf"]


@pytest.mark.parametrize("page", NOINDEX_PAGES, ids=NOINDEX_IDS)
def test_a_refetched_document_with_noindex_is_not_found(page) -> None:
    with site({"/doc": page}) as web:
        error = fetch_error(web)

    assert error.category is C.FETCH_NOT_FOUND
    assert error.message.startswith("noindex が指定されている: ")


@pytest.mark.parametrize("page", NOINDEX_PAGES, ids=NOINDEX_IDS)
def test_noindex_is_ignored_on_a_refetch_when_robots_are_ignored(page) -> None:
    with site({"/doc": page}) as web:
        document = create_connector(web, obey_robots=False).fetch(ref_to(web, "/doc"), MAX_BYTES)

    assert document.content


def test_noindex_added_after_the_enumeration_is_found_on_the_refetch() -> None:
    added = html(head='<meta name="robots" content="noindex">')
    with site({"/": in_turn(html(), added)}) as web:
        connector = create_connector(web, settings={"content_cache_max_bytes": 1})
        refs, _ = drain(open_stream(connector))

        with pytest.raises(ConnectorError) as exc_info:
            connector.fetch(refs[0], MAX_BYTES)

    assert exc_info.value.category is C.FETCH_NOT_FOUND


# --- 9.6 の上限と、取得した内容 ----------------------------------------------------------------


def test_a_declared_length_over_the_limit_is_oversize_without_reading_the_body() -> None:
    # 本文は申告より短い。読んでいれば途中切断になる。
    page = plain(b"", headers=("Content-Length: 500",), content_length=False)
    with site({"/doc": page}) as web:
        error = fetch_error(web, max_bytes=100)

    assert error.category is C.OVERSIZE


def test_the_expanded_size_over_the_limit_is_oversize() -> None:
    page = plain(gzip.compress(b"x" * 500), headers=("Content-Encoding: gzip",))
    with site({"/doc": page}) as web:
        error = fetch_error(web, max_bytes=100)

    assert error.category is C.OVERSIZE


def test_the_converted_size_over_the_limit_is_oversize() -> None:
    body = ("あ" * 40).encode("shift_jis")  # 80 バイトが、UTF-8 で 120 バイトになる。
    page = reply(body, content_type="text/plain; charset=Shift_JIS")
    with site({"/doc": page}) as web:
        connector = create_connector(web)

        assert len(connector.fetch(ref_to(web, "/doc"), 120).content) == 120
        with pytest.raises(ConnectorError) as exc_info:
            connector.fetch(ref_to(web, "/doc"), 100)

    assert exc_info.value.category is C.OVERSIZE


@pytest.mark.parametrize(
    ("content_type", "mime_type"),
    [("image/png", "image/png"), (None, "application/octet-stream")],
)
def test_returns_a_document_whose_type_is_no_longer_a_target(
    content_type: str | None, mime_type: str
) -> None:
    body = b"\x89PNG\r\n\x1a\n\xff"
    with site({"/doc": reply(body, content_type=content_type)}) as web:
        document = create_connector(web).fetch(ref_to(web, "/doc"), MAX_BYTES)

    assert document.content == body
    assert document.metadata.mime_type == mime_type


# --- 中断(11.3) -------------------------------------------------------------------------------


class Interrupt:
    def __init__(self) -> None:
        self.is_requested = False

    def __call__(self) -> bool:
        return self.is_requested


def interrupting(interrupt: Interrupt, handler):
    """応答を返す直前に中断を求めるページ。"""

    def respond(exchange) -> None:
        interrupt.is_requested = True
        handler(exchange)

    return respond


def test_stops_before_the_first_request() -> None:
    with site({"/": html()}) as web:
        connector = create_connector(web, interrupt=lambda: True)
        with pytest.raises(ConnectorInterrupted):
            open_stream(connector).next()
        with pytest.raises(ConnectorInterrupted):
            connector.fetch(ref_to(web, "/"), MAX_BYTES)

    assert web.all_requested_paths == []


def test_stops_between_pages_and_never_completes_afterwards() -> None:
    interrupt = Interrupt()
    with site({"/": html("/a"), "/a": html()}) as web:
        stream = open_stream(create_connector(web, interrupt=interrupt))
        stream.next()
        interrupt.is_requested = True
        with pytest.raises(ConnectorInterrupted):
            stream.next()
        interrupt.is_requested = False
        with pytest.raises(ConnectorInterrupted):
            stream.next()

    assert web.requested_paths == ["/"]


def test_does_not_complete_when_interrupted_after_the_last_page() -> None:
    interrupt = Interrupt()
    with site({"/": html()}) as web:
        stream = open_stream(create_connector(web, interrupt=interrupt))
        stream.next()
        interrupt.is_requested = True
        with pytest.raises(ConnectorInterrupted):
            stream.next()


def test_stops_before_a_redirect_step() -> None:
    interrupt = Interrupt()
    pages = {"/": interrupting(interrupt, redirect("/next")), "/next": html()}
    with site(pages) as web:
        stream = open_stream(create_connector(web, interrupt=interrupt))
        with pytest.raises(ConnectorInterrupted):
            stream.next()

    assert web.requested_paths == ["/"]


@pytest.mark.parametrize(("wait", "requested"), [("pacing", ["/"]), ("retry", ["/", "/a"])])
def test_stops_during_a_wait(wait: str, requested: list[str], caplog) -> None:
    caplog.set_level(logging.INFO)
    interrupt = Interrupt()
    waits_after_interrupt: list[float] = []

    def sleep(secs: float) -> None:
        # pacing は最初の待ち、retry は 503 の後の待ちで中断を求める。
        if wait == "pacing" or "/a" in web.requested_paths:
            waits_after_interrupt.append(secs)
            interrupt.is_requested = True

    pages = {"/": html("/a"), "/a": error_status("503 Service Unavailable")}
    with site(pages) as web:
        connector = create_connector(
            web,
            interrupt=interrupt,
            sleep=sleep,
            settings={"retry_backoff_initial_seconds": 20, "retry_backoff_max_seconds": 20},
            obey_robots=False,
        )
        with pytest.raises(ConnectorInterrupted):
            drain(open_stream(connector))

    assert len(waits_after_interrupt) == 1
    assert waits_after_interrupt[0] <= 1
    assert web.requested_paths == requested
    assert "列挙を終えた(ConnectorInterrupted)" in caplog.text


# --- close(11.5) ------------------------------------------------------------------------------


def test_a_closed_connector_cannot_be_used() -> None:
    with site({"/": html("/a"), "/a": html()}) as web:
        connector = create_connector(web)
        stream = open_stream(connector)
        ref = stream.next()

        connector.close()
        connector.close()

        with pytest.raises(ConnectorError) as from_next:
            stream.next()
        with pytest.raises(ConnectorError) as from_fetch:
            connector.fetch(ref, MAX_BYTES)

    assert from_next.value.category is C.CONNECTOR_INTERNAL_ERROR
    assert from_next.value.scope is ErrorScope.SOURCE
    assert from_fetch.value.category is C.CONNECTOR_INTERNAL_ERROR
    assert from_fetch.value.scope is ErrorScope.DOCUMENT
    assert web.requested_paths == ["/"]


def test_closing_the_connector_releases_the_unfinished_enumeration(caplog) -> None:
    caplog.set_level(logging.INFO)
    with site({"/": html("/a"), "/a": html()}) as web:
        connector = create_connector(web)
        open_stream(connector).next()

        connector.close()
        connector.close()

    # 列挙の状態を手放すときに出る。`stream.close` を呼んでいなくても出る。
    end_logs = [
        message
        for message in web_log_messages(caplog.records)
        if message.startswith("列挙を終えた(closed)")
    ]
    assert len(end_logs) == 1


# --- create・validate_config(8.1・12.4) --------------------------------------------------------


def test_create_does_not_communicate() -> None:
    with site({"/": html()}) as web:
        create_connector(web)

    assert web.all_requested_paths == []


def test_validate_config_and_create_reject_an_invalid_config() -> None:
    web_type = connector_type()

    for call in (web_type.validate_config, lambda config: web_type.create("src-web", config)):
        with pytest.raises(ConnectorError) as exc_info:
            call({"start_urls": []})
        assert exc_info.value.category is C.CONFIG_INVALID
