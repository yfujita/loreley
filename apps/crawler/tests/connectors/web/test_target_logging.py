"""処理対象のログ(Web 設計書 12.5・13.1): 要求の INFO と、列挙の失敗の WARN。"""

import logging

import pytest

from loreley_crawler.common.log_context import log_context
from loreley_crawler.connectors.interface import (
    ConnectorInterrupted,
    ErrorCategory,
)
from loreley_crawler.connectors.web import enumeration
from loreley_crawler.connectors.web.address_guard import PendingDnsThreads, WebNet
from tests.connectors.web.site_support import (
    LOGGER_NAME,
    Site,
    create_connector,
    drain,
    drain_all,
    enumerate_paths,
    enumeration_failure,
    error_status,
    html,
    in_turn,
    redirect,
    reply,
    site,
    web_log_messages,
)
from tests.connectors.web.transport_support import (
    fetch,
    new_pacer,
    new_transport,
    resolver,
    responds,
    response_bytes,
    serving,
)
from tests.fakes.session_stream import Completed, open_stream, without_stage

REQUEST_PREFIX = "要求を送る: "
MAX_BYTES = 10_000


@pytest.fixture(autouse=True)
def capture_info(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger=LOGGER_NAME)


def requested_in_logs(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        message.removeprefix(REQUEST_PREFIX)
        for message in web_log_messages(caplog.records)
        if message.startswith(REQUEST_PREFIX)
    ]


def received_by(web: Site) -> list[str]:
    return [web.url(path) for path in web.all_requested_paths]


def warnings_in_logs(caplog: pytest.LogCaptureFixture) -> list[str]:
    return web_log_messages(caplog.records, logging.WARNING)


def failure_warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [m for m in warnings_in_logs(caplog) if m.startswith("列挙に失敗した: ")]


# --- 要求の INFO ------------------------------------------------------------------------------


def test_the_url_is_logged_before_the_name_is_resolved(caplog: pytest.LogCaptureFixture) -> None:
    logged_at_resolve: list[list[str]] = []

    with serving(responds(response_bytes(b"ok"))) as server:
        resolve = resolver({"site.test": ("127.0.0.1",)})

        def recording_resolve(host: str, port: int) -> list:
            logged_at_resolve.append(requested_in_logs(caplog))
            return resolve(host, port)

        net = WebNet(
            resolve=recording_resolve,
            allow_loopback=True,
            pending_dns_threads=PendingDnsThreads(),
        )
        url = server.url("/a", host="site.test")

        fetch(new_transport(net=net), url)

    assert logged_at_resolve == [[url]]


def test_no_line_is_logged_for_a_request_interrupted_while_waiting(
    caplog: pytest.LogCaptureFixture,
) -> None:
    transport = new_transport(pacer=new_pacer(interrupt=lambda: True))

    with pytest.raises(ConnectorInterrupted):
        fetch(transport, "http://site.test/a")

    assert requested_in_logs(caplog) == []


def test_every_request_of_an_enumeration_is_logged_once_in_order(
    caplog: pytest.LogCaptureFixture,
) -> None:
    pages = {
        "/robots.txt": reply("User-agent: *\nDisallow: /private\n", content_type="text/plain"),
        "/": html("/moved", "/flaky", "/private/x"),
        "/moved": redirect("/new"),
        "/new": html(),
        "/flaky": in_turn(error_status("503 Service Unavailable"), html()),
    }
    with site(pages) as web:
        enumerate_paths(web, create_connector(web))

    assert requested_in_logs(caplog) == received_by(web)
    assert web.all_requested_paths == ["/robots.txt", "/", "/moved", "/new", "/flaky", "/flaky"]


def test_a_fetch_logs_each_request_and_nothing_for_kept_content(
    caplog: pytest.LogCaptureFixture,
) -> None:
    pages = {"/": html("/a.txt"), "/a.txt": reply("text", content_type="text/plain")}
    with site(pages) as web:
        connector = create_connector(web, obey_robots=False)
        refs, terminal = drain(open_stream(connector))
        assert isinstance(terminal, Completed)
        caplog.clear()

        connector.fetch(refs[0], MAX_BYTES)  # 列挙で保持した HTML
        assert requested_in_logs(caplog) == []
        connector.fetch(refs[1], MAX_BYTES)

    assert requested_in_logs(caplog) == [web.url("/a.txt")]


def test_the_request_line_does_not_contain_secrets(caplog: pytest.LogCaptureFixture) -> None:
    pages = {
        "/": html("/a;v=SECRET1?q=SECRET2"),
        "/a;v=SECRET1?q=SECRET2": reply("SECRET3", content_type="text/plain"),
    }
    with site(pages) as web:
        _refs, terminal = drain(open_stream(create_connector(web, obey_robots=False)))

    assert isinstance(terminal, Completed)
    assert web.all_requested_paths == ["/", "/a;v=SECRET1?q=SECRET2"]
    assert requested_in_logs(caplog) == [web.url("/"), web.url("/a;…") + "?…"]
    assert "SECRET" not in caplog.text


def test_the_request_line_does_not_contain_the_user_information(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with serving(responds(response_bytes(b"ok"))) as server:
        transport = new_transport()
        url = server.url("/a")

        # 設定と抽出は資格情報つきの URL を通さないので、通信の層に直接渡して確かめる。
        fetch(transport, url.replace("//", "//user:SECRET@"))

    assert requested_in_logs(caplog) == [url]
    assert "SECRET" not in caplog.text


def test_every_line_of_the_connector_carries_the_log_context(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # 要求・リトライ・ペーシングの警告・列挙の開始と終了は、それぞれ別のモジュールが出す。
    pages = {
        "/robots.txt": reply("User-agent: *\nCrawl-delay: 999\n", content_type="text/plain"),
        "/": in_turn(error_status("503 Service Unavailable"), html()),
    }
    with site(pages) as web:
        connector = create_connector(web)
        with log_context(job_id="J", stage="enumerate"):
            enumerate_paths(web, connector)

    logged = [r for r in caplog.records if r.name == LOGGER_NAME]
    assert {r.module for r in logged} == {"enumeration", "transport", "retry", "pacing"}
    assert all(r.getMessage().startswith("[job_id=J stage=enumerate] ") for r in logged)


# --- display_name ----------------------------------------------------------------------------


def test_a_ref_has_the_display_form_of_the_url(caplog: pytest.LogCaptureFixture) -> None:
    with site({"/": html("/a?q=SECRET"), "/a?q=SECRET": html()}) as web:
        refs, _ = drain(open_stream(create_connector(web, obey_robots=False)))

    assert [ref.display_name for ref in refs] == [web.url("/"), web.url("/a") + "?…"]
    assert refs[1].external_id == web.url("/a?q=SECRET")
    assert refs[1].locator == web.url("/a?q=SECRET")


# --- 列挙の失敗の WARN -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("pages", "failed_path", "category"),
    [
        ({"/": error_status("404 Not Found")}, "/", ErrorCategory.SOURCE_NOT_FOUND),
        (
            {"/": error_status("503 Service Unavailable")},
            "/",
            ErrorCategory.SOURCE_UNREACHABLE,
        ),
        # 転送先で失敗しても、取り出した URL を出す。
        (
            {"/": redirect("/b"), "/b": error_status("403 Forbidden")},
            "/",
            ErrorCategory.SOURCE_ACCESS_DENIED,
        ),
    ],
    ids=["start-url", "retries-exhausted", "redirect-target"],
)
def test_a_failed_enumeration_is_warned_once_with_the_requested_url(
    pages, failed_path: str, category: ErrorCategory, caplog: pytest.LogCaptureFixture
) -> None:
    with site(pages) as web:
        stream = open_stream(create_connector(web, obey_robots=False))
        _, failure = drain(stream)
        with pytest.raises(type(failure)):
            stream.next()

    assert failure.category is category
    assert failure_warnings(caplog) == [
        f"列挙に失敗した: url={web.url(failed_path)} reason={category.value} "
        f"detail={failure.message}"
    ]


def test_a_failure_of_robots_txt_is_warned_with_the_page_url(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with site({"/robots.txt": error_status("500 Internal Server Error"), "/": html()}) as web:
        failure = enumeration_failure(create_connector(web))

    [warning] = failure_warnings(caplog)
    assert warning.startswith(f"列挙に失敗した: url={web.url('/')} reason={failure.category.value}")


def test_the_failure_is_warned_before_the_summary(caplog: pytest.LogCaptureFixture) -> None:
    with site({"/": error_status("404 Not Found")}) as web:
        enumeration_failure(create_connector(web))

    messages = [without_stage(r.getMessage()) for r in caplog.records if r.name == LOGGER_NAME]
    positions = [
        next(i for i, message in enumerate(messages) if message.startswith(start))
        for start in ("列挙に失敗した", "列挙を終えた")
    ]
    assert positions == sorted(positions)


@pytest.mark.parametrize(
    ("failing", "url_path"),
    [("to_request_target", "/"), ("raise_if_interrupted", None)],
    ids=["while-processing-a-url", "without-a-url"],
)
def test_an_unexpected_exception_is_warned_without_its_message(
    failing: str,
    url_path: str | None,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_args: object) -> None:
        raise OSError(5, "SECRET message")

    monkeypatch.setattr(enumeration, failing, fail)
    with site({"/": html()}) as web:
        stream = open_stream(create_connector(web, obey_robots=False))
        with pytest.raises(OSError):
            stream.next()
        with pytest.raises(OSError):
            stream.next()

    url = "-" if url_path is None else web.url(url_path)
    assert failure_warnings(caplog) == [
        f"列挙に失敗した: url={url} reason=connector_internal_error "
        "detail=想定外の例外: OSError EIO"
    ]
    assert "SECRET" not in caplog.text


def test_the_failure_warning_does_not_contain_secrets(caplog: pytest.LogCaptureFixture) -> None:
    start_path = "/a;v=SECRET1?q=SECRET2"
    pages = {
        start_path: reply("SECRET3", status="403 Forbidden", content_type="text/plain"),
    }
    with site(pages) as web:
        enumeration_failure(create_connector(web, start_path, obey_robots=False))

    assert len(failure_warnings(caplog)) == 1
    assert "SECRET" not in caplog.text


def test_skipped_pages_are_not_warned_by_the_connector(caplog: pytest.LogCaptureFixture) -> None:
    # スキップの WARN は `crawl` が出す。
    pages = {"/": html("/a", "/b"), "/a": error_status("403 Forbidden"), "/b": html()}
    with site(pages) as web:
        _, skips, terminal = drain_all(open_stream(create_connector(web, obey_robots=False)))

    assert (len(skips), terminal) == (1, Completed())
    assert warnings_in_logs(caplog) == []


def test_excluded_pages_are_not_warned(caplog: pytest.LogCaptureFixture) -> None:
    pages = {
        "/robots.txt": reply("User-agent: *\nDisallow: /private\n", content_type="text/plain"),
        "/": html("/missing", "/gone", "/private/x", "/noindex", "http://other.test/out"),
        "/gone": error_status("410 Gone"),
        "/noindex": html(head='<meta name="robots" content="noindex">'),
    }
    with site(pages) as web:
        enumerate_paths(web, create_connector(web))

    assert warnings_in_logs(caplog) == []


def test_an_enumeration_that_succeeds_by_a_retry_is_not_warned(
    caplog: pytest.LogCaptureFixture,
) -> None:
    pages = {"/": in_turn(error_status("503 Service Unavailable"), html())}
    with site(pages) as web:
        enumerate_paths(web, create_connector(web, obey_robots=False))

    assert warnings_in_logs(caplog) == []


def test_an_interrupted_or_closed_enumeration_is_not_warned(
    caplog: pytest.LogCaptureFixture,
) -> None:
    interrupted: list[bool] = []
    with site({"/": html("/a"), "/a": html()}) as web:
        stream = open_stream(create_connector(web, interrupt=lambda: bool(interrupted)))
        stream.next()
        interrupted.append(True)
        with pytest.raises(ConnectorInterrupted):
            stream.next()

        closed = open_stream(create_connector(web))
        closed.next()
        closed.close()
        with pytest.raises(RuntimeError):
            closed.next()

    assert warnings_in_logs(caplog) == []
