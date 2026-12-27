"""`classify` のテスト(Web 設計書 13.1 の `classify` の行。8章と 7.5 の表)。"""

import pytest

from loreley_crawler.connectors.interface import (
    ConnectorError,
    EnumerationSkipReason,
    ErrorCategory,
)
from loreley_crawler.connectors.web.classify import (
    PageOutcome,
    PageSkipped,
    Refusal,
    RequestFailure,
    RequestRefused,
    ensure_fetched_document,
    fetch_failure_error,
    judge_enumeration_failure,
    judge_enumeration_status,
    oversize_error,
    unparsable_html_error,
)
from loreley_crawler.connectors.web.content import ensure_within_limit
from loreley_crawler.connectors.web.retry import EnumerationRetrier, FailureKind, TransportError
from loreley_crawler.connectors.web.robots import RobotsUnavailable
from loreley_crawler.connectors.web.settings import WebSettings
from loreley_crawler.connectors.web.transport import BodyLimit, RequestTarget
from tests.connectors.web.transport_support import (
    chunked,
    follow_any,
    new_transport,
    read_all,
    responds,
    response_bytes,
    serving,
    target,
)

URL = "https://wiki.example/docs/a?page=1"
DISPLAY_URL = "https://wiki.example/docs/a?…"

C = ErrorCategory
R = EnumerationSkipReason
DOCUMENT = PageOutcome.HAS_CONTENT
SKIP = PageOutcome.NOT_DOCUMENT
WARN = PageOutcome.NOT_DOCUMENT_WITH_WARNING


# 列挙の判定の結果。`PageOutcome` は続行、`ErrorCategory` は列挙の失敗、`EnumerationSkipReason` は
# そのページのスキップ。
type Judgement = PageOutcome | ErrorCategory | EnumerationSkipReason


def enumeration_result(status: int, start_index: int | None) -> Judgement:
    try:
        return judge_enumeration_status(status, URL, start_index=start_index)
    except ConnectorError as error:
        return error.category
    except PageSkipped as skipped:
        return skipped.failure.reason


def failure_result(failure: RequestFailure, start_index: int | None) -> Judgement:
    try:
        return judge_enumeration_failure(failure, URL, start_index=start_index)
    except ConnectorError as error:
        return error.category
    except PageSkipped as skipped:
        return skipped.failure.reason


def fetch_result(status: int, final_url: str = URL) -> ErrorCategory | None:
    try:
        ensure_fetched_document(status, final_url=final_url, external_id=URL)
    except ConnectorError as error:
        return error.category
    return None


UNREACHABLE = C.SOURCE_UNREACHABLE


@pytest.mark.parametrize(
    ("status", "start", "page"),
    [
        (200, DOCUMENT, DOCUMENT),
        (201, UNREACHABLE, SKIP),
        (204, UNREACHABLE, SKIP),
        (206, UNREACHABLE, SKIP),
        (404, C.SOURCE_NOT_FOUND, SKIP),
        (410, C.SOURCE_NOT_FOUND, SKIP),
        (401, C.SOURCE_ACCESS_DENIED, R.ACCESS_DENIED),
        (403, C.SOURCE_ACCESS_DENIED, R.ACCESS_DENIED),
        (407, C.SOURCE_ACCESS_DENIED, R.ACCESS_DENIED),
        (400, UNREACHABLE, WARN),
        (405, UNREACHABLE, WARN),
        (406, UNREACHABLE, WARN),
        (414, UNREACHABLE, WARN),
        (418, UNREACHABLE, WARN),
        (451, UNREACHABLE, WARN),
        (408, UNREACHABLE, R.UNREACHABLE),
        (423, UNREACHABLE, R.UNREACHABLE),
        (425, UNREACHABLE, R.UNREACHABLE),
        (429, UNREACHABLE, R.UNREACHABLE),
        (500, UNREACHABLE, R.UNREACHABLE),
        (501, UNREACHABLE, R.UNREACHABLE),
        (502, UNREACHABLE, R.UNREACHABLE),
        (503, UNREACHABLE, R.UNREACHABLE),
        (504, UNREACHABLE, R.UNREACHABLE),
        (505, UNREACHABLE, R.UNREACHABLE),
        (599, UNREACHABLE, R.UNREACHABLE),
        # `Location` のない 3xx(`transport` が辿らなかったもの)、1xx。
        (101, UNREACHABLE, R.OTHER),
        (300, UNREACHABLE, R.OTHER),
        (302, UNREACHABLE, R.OTHER),
        (304, UNREACHABLE, R.OTHER),
    ],
)
def test_judges_enumeration_statuses(status: int, start: object, page: object) -> None:
    assert enumeration_result(status, 0) == start
    assert enumeration_result(status, None) == page


FAILURE_ROWS = {
    FailureKind.CONNECT: (UNREACHABLE, R.UNREACHABLE),
    FailureKind.TIMEOUT: (UNREACHABLE, R.UNREACHABLE),
    FailureKind.TRUNCATED: (UNREACHABLE, R.UNREACHABLE),
    FailureKind.TLS_VERIFICATION: (UNREACHABLE, R.CONNECTION_NOT_ALLOWED),
    FailureKind.ADDRESS_DENIED: (C.SOURCE_ACCESS_DENIED, R.CONNECTION_NOT_ALLOWED),
    FailureKind.BAD_RESPONSE: (UNREACHABLE, R.OTHER),
    FailureKind.DECODE_ERROR: (UNREACHABLE, R.UNPARSABLE),
    FailureKind.BODY_TOO_LARGE: (UNREACHABLE, R.UNPARSABLE),
    FailureKind.REDIRECT_LOOP: (UNREACHABLE, R.REDIRECT_REFUSED),
    FailureKind.TOO_MANY_REDIRECTS: (UNREACHABLE, R.REDIRECT_REFUSED),
    # Crawler の側の障害は、起点以外でもスキップにしない。
    FailureKind.RESOURCE_EXHAUSTED: (UNREACHABLE, C.CONNECTOR_INTERNAL_ERROR),
}


@pytest.mark.parametrize("kind", list(FailureKind))
def test_judges_enumeration_transport_failures(kind: FailureKind) -> None:
    failure = TransportError(kind, "SomeError", URL)

    assert (failure_result(failure, 1), failure_result(failure, None)) == FAILURE_ROWS[kind]


@pytest.mark.parametrize(
    ("failure", "start", "page"),
    [
        (RequestRefused(Refusal.OUT_OF_SCOPE), UNREACHABLE, R.REDIRECT_REFUSED),
        (RequestRefused(Refusal.LOGIN_PAGE), C.SOURCE_ACCESS_DENIED, R.ACCESS_DENIED),
        (RequestRefused(Refusal.ROBOTS_DENIED), C.SOURCE_ACCESS_DENIED, SKIP),
        (RobotsUnavailable("HTTP 503"), UNREACHABLE, R.ROBOTS_UNAVAILABLE),
        (
            RobotsUnavailable("x", failure_kind=FailureKind.TLS_VERIFICATION),
            UNREACHABLE,
            R.ROBOTS_UNAVAILABLE,
        ),
        (
            RobotsUnavailable("x", failure_kind=FailureKind.ADDRESS_DENIED),
            C.SOURCE_ACCESS_DENIED,
            R.CONNECTION_NOT_ALLOWED,
        ),
        (
            RobotsUnavailable("x", failure_kind=FailureKind.RESOURCE_EXHAUSTED),
            UNREACHABLE,
            C.CONNECTOR_INTERNAL_ERROR,
        ),
    ],
)
def test_judges_refusals_and_unavailable_robots(
    failure: RequestFailure, start: object, page: object
) -> None:
    assert failure_result(failure, 0) == start
    assert failure_result(failure, None) == page


def test_judges_unparsable_html() -> None:
    start = unparsable_html_error(URL, start_index=0)
    page = unparsable_html_error(URL, start_index=None)

    assert isinstance(start, ConnectorError) and start.category == UNREACHABLE
    assert isinstance(page, PageSkipped) and page.failure.reason == R.UNPARSABLE


@pytest.mark.parametrize(
    ("status", "category"),
    [
        (200, None),
        (204, C.FETCH_TRANSIENT),
        (304, C.FETCH_TRANSIENT),
        (401, C.FETCH_PERMISSION_DENIED),
        (403, C.FETCH_PERMISSION_DENIED),
        (407, C.FETCH_PERMISSION_DENIED),
        (400, C.FETCH_NOT_FOUND),
        (404, C.FETCH_NOT_FOUND),
        (410, C.FETCH_NOT_FOUND),
        (451, C.FETCH_NOT_FOUND),
        (408, C.FETCH_TRANSIENT),
        (423, C.FETCH_TRANSIENT),
        (425, C.FETCH_TRANSIENT),
        (429, C.FETCH_TRANSIENT),
        (500, C.FETCH_TRANSIENT),
        (503, C.FETCH_TRANSIENT),
        (505, C.FETCH_TRANSIENT),
    ],
)
def test_judges_fetched_statuses(status: int, category: ErrorCategory | None) -> None:
    assert fetch_result(status) == category


@pytest.mark.parametrize("status", [200, 403, 503])
def test_reports_a_fetched_document_that_has_moved_as_not_found(status: int) -> None:
    assert fetch_result(status, "https://wiki.example/docs/b") == C.FETCH_NOT_FOUND


@pytest.mark.parametrize("kind", list(FailureKind))
def test_judges_fetch_transport_failures(kind: FailureKind) -> None:
    expected = {
        FailureKind.BODY_TOO_LARGE: C.OVERSIZE,
        FailureKind.REDIRECT_LOOP: C.FETCH_NOT_FOUND,
        FailureKind.TOO_MANY_REDIRECTS: C.FETCH_NOT_FOUND,
    }.get(kind, C.FETCH_TRANSIENT)

    assert fetch_failure_error(TransportError(kind, "SomeError", URL), URL).category == expected


@pytest.mark.parametrize(
    ("failure", "category"),
    [
        (RequestRefused(Refusal.OUT_OF_SCOPE), C.FETCH_NOT_FOUND),
        (RequestRefused(Refusal.ROBOTS_DENIED), C.FETCH_NOT_FOUND),
        (RequestRefused(Refusal.LOGIN_PAGE), C.FETCH_PERMISSION_DENIED),
        (RobotsUnavailable("HTTP 503"), C.FETCH_TRANSIENT),
        (RobotsUnavailable("x", failure_kind=FailureKind.ADDRESS_DENIED), C.FETCH_TRANSIENT),
    ],
)
def test_judges_refusals_and_unavailable_robots_in_fetch(
    failure: RequestFailure, category: ErrorCategory
) -> None:
    assert fetch_failure_error(failure, URL).category == category


def test_uses_the_same_oversize_error_as_the_content_check() -> None:
    with pytest.raises(ConnectorError) as from_content:
        ensure_within_limit(2, 1)

    assert oversize_error().args == from_content.value.args


def raised_message(status: int, url: str = URL, start_index: int | None = None) -> str:
    """起点は列挙の失敗の、起点以外はスキップの説明文。"""
    try:
        judge_enumeration_status(status, url, start_index=start_index)
    except ConnectorError as error:
        return error.message
    except PageSkipped as skipped:
        return skipped.failure.message_for(skipped.url)
    pytest.fail(f"HTTP {status} is judged")


def test_describes_a_failure_with_the_fixed_phrase_and_the_displayed_url() -> None:
    assert raised_message(503) == (
        f"範囲内のページを判定できない(HTTP 503、再試行の上限): {DISPLAY_URL}"
    )
    assert raised_message(500) == f"範囲内のページを判定できない(HTTP 500): {DISPLAY_URL}"
    assert raised_message(403) == f"アクセスする権限がない(HTTP 403): {DISPLAY_URL}"
    assert raised_message(400, start_index=2) == (
        f"起点を判定できない(start_urls[2]、HTTP 400): {DISPLAY_URL}"
    )
    assert raised_message(404, start_index=0) == (
        f"起点が存在しない(start_urls[0]、HTTP 404): {DISPLAY_URL}"
    )


@pytest.mark.parametrize(
    ("failure", "phrase"),
    [
        (RequestRefused(Refusal.OUT_OF_SCOPE), "範囲外へ転送された"),
        (RequestRefused(Refusal.LOGIN_PAGE), "ログイン画面へ転送された"),
        (RequestRefused(Refusal.ROBOTS_DENIED), "robots.txt で拒否された"),
        (TransportError(FailureKind.REDIRECT_LOOP, "x", URL), "リダイレクトがループした"),
        (
            TransportError(FailureKind.TOO_MANY_REDIRECTS, "x", URL),
            "リダイレクトの回数が上限を超えた",
        ),
        (TransportError(FailureKind.TLS_VERIFICATION, "x", URL), "TLS 証明書を検証できない"),
        (TransportError(FailureKind.ADDRESS_DENIED, "x", URL), "接続できないアドレス"),
        (
            TransportError(FailureKind.BODY_TOO_LARGE, "x", URL),
            "HTML が上限を超えリンクを抽出できない",
        ),
        (RobotsUnavailable("HTTP 500"), "robots.txt を取得できない"),
    ],
)
def test_names_the_cause_in_the_message(failure: RequestFailure, phrase: str) -> None:
    with pytest.raises(ConnectorError) as error:
        judge_enumeration_failure(failure, URL, start_index=0)

    assert error.value.message.startswith(f"{phrase}(start_urls[0]")
    assert error.value.message.endswith(f": {DISPLAY_URL}")


def test_never_puts_secrets_or_the_failing_url_in_the_message() -> None:
    requested = "https://wiki.example/a;jsessionid=S3CRET?token=S3CRET"
    failure = TransportError(FailureKind.TIMEOUT, "ReadTimeoutError", "https://other.test/x")

    with pytest.raises(PageSkipped) as skipped:
        judge_enumeration_failure(failure, requested, start_index=None)

    assert skipped.value.failure.message_for(skipped.value.url) == (
        "範囲内のページを判定できない(timeout: ReadTimeoutError、再試行の上限): "
        "https://wiki.example/a;…?…"
    )
    assert "S3CRET" not in fetch_failure_error(failure, requested).message


def test_keeps_the_message_within_the_length_limit_on_one_line() -> None:
    url = "https://wiki.example/" + "a" * 3000

    message = raised_message(503, url)

    assert len(message) <= 512
    assert "\n" not in message
    assert message.endswith("a" * 100)


# 7.5 の「途中切断と応答の異常」の表を、通信からリトライを通して判定まで確かめる。
# `Content-Length` を超える受信は、`http.client` が長さで打ち切るので検知できない。
CUT_OFF_RESPONSES = {
    "chunked": b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n10\r\nshort",
    "content-length": b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\nshort",
}
# 起点以外のページのスキップの理由。展開の失敗は解析できない応答、ほかはその他。
MALFORMED_SKIP_REASONS = {
    "invalid-content-length": R.OTHER,
    "conflicting-content-length": R.OTHER,
    "corrupt-gzip": R.UNPARSABLE,
    "six-encodings": R.UNPARSABLE,
    "header-line": R.OTHER,
    "status-line": R.OTHER,
}
MALFORMED_RESPONSES = {
    "invalid-content-length": b"HTTP/1.1 200 OK\r\nContent-Length: abc\r\n\r\n",
    "conflicting-content-length": (
        b"HTTP/1.1 200 OK\r\nContent-Length: 1\r\nContent-Length: 2\r\n\r\nab"
    ),
    "corrupt-gzip": response_bytes(b"not gzip", headers=("Content-Encoding: gzip",)),
    "six-encodings": response_bytes(
        b"x", headers=("Content-Encoding: gzip, gzip, gzip, gzip, gzip, gzip",)
    ),
    "header-line": b"HTTP/1.1 200 OK\r\nbroken header\r\nContent-Length: 0\r\n\r\n",
    "status-line": b"nonsense\r\n\r\n",
}


def request_failure(
    response: bytes, *, retrier: EnumerationRetrier | None, body_limit: int | None = None
) -> tuple[TransportError, int]:
    with serving(responds(response)) as server:
        transport = new_transport()

        def request() -> object:
            body_policy = read_all if body_limit is None else lambda _head: BodyLimit(body_limit)
            return transport.request(
                target(server.url()), follow=follow_any, body_policy=body_policy
            )

        with pytest.raises(TransportError) as error:
            if retrier is None:
                request()
            else:
                retrier.run(request, display_url=server.url())
    return error.value, len(server.requests)


def new_retrier() -> EnumerationRetrier:
    return EnumerationRetrier(WebSettings(), sleep=lambda _secs: None, random_source=lambda: 0.0)


@pytest.mark.parametrize("name", list(CUT_OFF_RESPONSES))
def test_fails_a_cut_off_response_after_retries(name: str) -> None:
    failure, num_requests = request_failure(CUT_OFF_RESPONSES[name], retrier=new_retrier())

    assert (failure.kind, num_requests) == (FailureKind.TRUNCATED, 3)
    assert failure_result(failure, 0) == UNREACHABLE
    assert failure_result(failure, None) == R.UNREACHABLE


@pytest.mark.parametrize("name", list(MALFORMED_RESPONSES))
def test_fails_a_malformed_response_without_retry(name: str) -> None:
    failure, num_requests = request_failure(MALFORMED_RESPONSES[name], retrier=new_retrier())

    assert num_requests == 1
    assert failure_result(failure, 0) == UNREACHABLE
    assert failure_result(failure, None) == MALFORMED_SKIP_REASONS[name]


@pytest.mark.parametrize("name", [*CUT_OFF_RESPONSES, *MALFORMED_RESPONSES])
def test_reports_a_broken_response_in_fetch_as_transient(name: str) -> None:
    response = (CUT_OFF_RESPONSES | MALFORMED_RESPONSES)[name]

    failure, _ = request_failure(response, retrier=None)

    assert fetch_failure_error(failure, URL).category == C.FETCH_TRANSIENT


def test_does_not_count_an_oversized_page_as_cut_off() -> None:
    response = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n" + chunked(b"x" * 100)

    failure, num_requests = request_failure(response, retrier=new_retrier(), body_limit=10)

    assert (failure.kind, num_requests) == (FailureKind.BODY_TOO_LARGE, 1)
    assert failure_result(failure, None) == R.UNPARSABLE


def test_receives_a_refusal_raised_while_following_a_redirect() -> None:
    def refuse(_current: RequestTarget, _location: str) -> RequestTarget:
        raise RequestRefused(Refusal.OUT_OF_SCOPE)

    redirect = response_bytes(status="302 Found", headers=("Location: http://other.test/",))
    with serving(responds(redirect)) as server, pytest.raises(RequestRefused) as refused:
        transport = new_transport()
        new_retrier().run(
            lambda: transport.request(target(server.url()), follow=refuse, body_policy=read_all),
            display_url=server.url(),
        )

    assert len(server.requests) == 1
    assert failure_result(refused.value, None) == R.REDIRECT_REFUSED
