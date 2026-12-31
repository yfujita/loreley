"""列挙のテスト(Web 設計書 13.1 の `enumeration` の行。6.1 の規則 (1)〜(5)・6.5・8.1・8.2)。"""

import gzip
import logging

import pytest

from loreley_crawler.connectors.interface import (
    Completed,
    DocumentRef,
    EnumerationSkipReason,
    ErrorCategory,
)
from loreley_crawler.connectors.web.enumeration import DistinctUrlCounter
from loreley_crawler.connectors.web.urls import Exclusion
from tests.connectors.web.site_support import (
    HOST,
    REFUSED_REDIRECT_TARGETS,
    create_connector,
    drain,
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

C = ErrorCategory
R = EnumerationSkipReason


def robots(body: str):
    return reply(body, content_type="text/plain")


# --- 幅優先と、URL の状態 ----------------------------------------------------------------------


def test_follows_links_breadth_first_in_the_order_of_appearance() -> None:
    pages = {
        "/": html("/a", "/b"),
        "/a": html("/c", "/"),
        "/b": html("/d", "/a"),
        "/c": html(),
        "/d": html(),
    }
    with site(pages) as web:
        found = enumerate_paths(web, create_connector(web))

    assert found == ["/", "/a", "/b", "/c", "/d"]
    assert web.requested_paths == ["/", "/a", "/b", "/c", "/d"]


REDIRECT_TO_PENDING = {
    "/": html("/page-a", "/page-b"),
    "/page-a": redirect("/page-b"),
    "/page-b": html("/page-c"),
    "/page-c": html(),
}


def test_a_redirect_to_a_waiting_url_is_processed_as_that_url_and_not_requested_again() -> None:
    with site(REDIRECT_TO_PENDING) as web:
        found = enumerate_paths(web, create_connector(web, max_pages=3))

    assert found == ["/", "/page-b", "/page-c"]
    assert web.requested_paths == ["/", "/page-a", "/page-b", "/page-c"]


def test_max_pages_counts_the_requested_urls_and_not_the_redirect_stages() -> None:
    with site(REDIRECT_TO_PENDING) as web:
        refs, terminal = drain(create_connector(web, max_pages=2).enumerate())

    assert terminal == Completed(truncated_at_page_limit=2)
    assert paths_of(web, refs) == ["/", "/page-b"]
    assert web.requested_paths == ["/", "/page-a", "/page-b"]


@pytest.mark.parametrize(
    "second_response",
    [
        reply(b"abc", headers=("Content-Length: 30",), content_length=False),
        html("/page-d"),
    ],
    ids=["truncated", "other-links"],
)
def test_the_body_of_an_already_processed_url_is_discarded(second_response) -> None:
    pages = {
        "/": html("/page-b", "/page-a"),
        "/page-a": redirect("/page-b"),
        # 2 回目の本文がどうであれ、文書とリンクは最初の応答で決まっている(状態は判定する)。
        "/page-b": in_turn(html("/page-c"), second_response),
        "/page-c": html(),
    }
    with site(pages) as web:
        found = enumerate_paths(web, create_connector(web))

    assert found == ["/", "/page-b", "/page-c"]
    assert web.requested_paths == ["/", "/page-b", "/page-a", "/page-b", "/page-c"]


def test_the_urls_passed_through_by_a_redirect_are_not_requested_later() -> None:
    pages = {
        "/": html("/old", "/moved"),
        "/old": redirect("/moved"),
        "/moved": redirect("/new"),
        "/new": html(),
    }
    with site(pages) as web:
        found = enumerate_paths(web, create_connector(web, max_pages=2))

    assert found == ["/", "/new"]
    assert web.requested_paths == ["/", "/old", "/moved", "/new"]


def test_the_links_of_a_redirect_target_resolve_against_the_target() -> None:
    pages = {
        "/": html("/docs"),
        "/docs": redirect("/docs/"),
        "/docs/": html("page"),
        "/docs/page": html(),
    }
    with site(pages) as web:
        found = enumerate_paths(web, create_connector(web))

    assert found == ["/", "/docs/", "/docs/page"]


# --- 起点の表は、要求した URL で選ぶ ------------------------------------------------------------


def test_a_start_url_redirecting_to_another_start_url_is_classified_once() -> None:
    pages = {"/s1": redirect("/s2"), "/s2": html()}
    with site(pages) as web:
        found = enumerate_paths(web, create_connector(web, "/s1", "/s2"))

    assert found == ["/s2"]
    assert web.requested_paths == ["/s1", "/s2"]


def test_a_start_url_redirecting_to_a_processed_start_url_is_discarded() -> None:
    pages = {"/s1": redirect("/s2"), "/s2": html()}
    with site(pages) as web:
        found = enumerate_paths(
            web, create_connector(web, "/s2", "/s1", include_prefixes=[web.url("/")])
        )

    assert found == ["/s2"]
    assert web.requested_paths == ["/s2", "/s1", "/s2"]


def test_a_page_redirecting_to_a_start_url_is_discarded() -> None:
    pages = {
        "/": html("/a"),
        "/a": redirect("/"),
    }
    with site(pages) as web:
        found = enumerate_paths(web, create_connector(web))

    assert found == ["/"]


@pytest.mark.parametrize(
    ("status", "category"),
    [
        ("404 Not Found", C.SOURCE_NOT_FOUND),
        ("403 Forbidden", C.SOURCE_ACCESS_DENIED),
        ("400 Bad Request", C.SOURCE_UNREACHABLE),
        ("204 No Content", C.SOURCE_UNREACHABLE),
    ],
)
def test_a_start_url_that_is_not_a_document_fails_the_enumeration(
    status: str, category: ErrorCategory
) -> None:
    with site({"/": error_status(status)}) as web:
        error = enumeration_failure(create_connector(web))

    assert error.category is category


def test_the_start_table_applies_to_the_url_that_was_requested() -> None:
    # 起点の転送先が 404 なら起点の失敗。起点でない URL の転送先が 404 なら文書にしないだけ。
    with site({"/": redirect("/gone")}) as web:
        error = enumeration_failure(create_connector(web))
    with site({"/": html("/a"), "/a": redirect("/gone")}) as other:
        found = enumerate_paths(other, create_connector(other))

    assert error.category is C.SOURCE_NOT_FOUND
    assert "start_urls[0]" in error.message
    assert found == ["/"]


# --- 起点以外の判定できないページは、スキップして続ける ----------------------------------------


@pytest.mark.parametrize(
    ("page", "reason", "phrase"),
    [
        (
            error_status("500 Internal Server Error"),
            R.UNREACHABLE,
            "判定できない(HTTP 500)",
        ),
        (error_status("403 Forbidden"), R.ACCESS_DENIED, "アクセスする権限がない(HTTP 403)"),
        (error_status("503 Service Unavailable"), R.UNREACHABLE, "再試行の上限"),
        (error_status("304 Not Modified"), R.OTHER, "HTTP 304"),
        (error_status("302 Found"), R.OTHER, "HTTP 302"),
        (redirect("http://elsewhere.example/x"), R.REDIRECT_REFUSED, "範囲外へ転送された"),
        (redirect("ftp://site.test/x"), R.REDIRECT_REFUSED, "範囲外へ転送された"),
        (redirect("/a"), R.REDIRECT_REFUSED, "リダイレクトがループした"),
        (reply(b"<html>", headers=("Content-Encoding: br",)), R.UNPARSABLE, "decode_error"),
        (
            reply(b"abc", content_type="text/html", headers=("Content-Length: 9",)),
            R.OTHER,
            "bad_response",
        ),
        (html(head="<b>" * 300), R.UNPARSABLE, "HTML を解析できない"),
    ],
)
def test_a_page_that_cannot_be_judged_is_skipped(
    page, reason: EnumerationSkipReason, phrase: str
) -> None:
    pages = {"/": html("/a", "/b"), "/a": page, "/b": html()}
    with site(pages) as web:
        refs, skips, terminal = drain_all(create_connector(web).enumerate())

    assert terminal == Completed()
    assert paths_of(web, refs) == ["/", "/b"]
    [skip] = skips
    assert (skip.reason, skip.consecutive_count) == (reason, 1)
    assert phrase in skip.message
    assert skip.message.endswith(web.url("/a"))
    assert skip.display_name == web.url("/a")


@pytest.mark.parametrize(
    ("page", "phrase", "settings"),
    [
        # 応答せずに閉じる。
        (lambda _exchange: None, "truncated", {}),
        (lambda exchange: exchange.wait(), "timeout", {"read_timeout_seconds": 0.2}),
    ],
    ids=["closed-without-response", "read-timeout"],
)
def test_a_page_that_does_not_answer_is_retried_and_skipped(
    page, phrase: str, settings: dict[str, object]
) -> None:
    pages = {"/": html("/a", "/b"), "/a": page, "/b": html()}
    with site(pages) as web:
        refs, [skip], terminal = drain_all(create_connector(web, settings=settings).enumerate())

    assert terminal == Completed()
    assert paths_of(web, refs) == ["/", "/b"]
    assert skip.reason is R.UNREACHABLE
    assert phrase in skip.message
    assert "再試行の上限" in skip.message
    assert web.requested_paths == ["/", "/a", "/a", "/a", "/b"]


@pytest.mark.parametrize(
    ("host", "obey_robots", "reason", "phrase"),
    [
        ("unknown.test", True, R.ROBOTS_UNAVAILABLE, "connect"),
        ("unknown.test", False, R.UNREACHABLE, "connect"),
        ("denied.test", True, R.CONNECTION_NOT_ALLOWED, "接続できないアドレス"),
        ("denied.test", False, R.CONNECTION_NOT_ALLOWED, "接続できないアドレス"),
    ],
)
def test_a_link_to_a_host_that_cannot_be_reached_is_skipped(
    host: str, obey_robots: bool, reason: EnumerationSkipReason, phrase: str
) -> None:
    other_url = f"http://{host}/x"
    with site({"/": html(other_url, "/b"), "/b": html()}) as web:
        connector = create_connector(
            web, include_prefixes=[web.url("/"), f"http://{host}/"], obey_robots=obey_robots
        )
        refs, [skip], terminal = drain_all(connector.enumerate())

    assert terminal == Completed()
    assert paths_of(web, refs) == ["/", "/b"]
    assert skip.reason is reason
    assert phrase in skip.message
    assert skip.message.endswith(other_url)
    assert web.requested_paths == ["/", "/b"]


@pytest.mark.parametrize("target", REFUSED_REDIRECT_TARGETS)
def test_a_redirect_to_a_url_excluded_by_the_scope_rules_is_not_requested(
    target: str, caplog
) -> None:
    caplog.set_level(logging.DEBUG)
    pages = {"/docs/": html("/docs/a"), "/docs/a": redirect(target), target: html()}
    with site(pages) as web:
        connector = create_connector(web, "/docs/", exclude_prefixes=[web.url("/docs/skip/")])
        _, [skip], terminal = drain_all(connector.enumerate())

    assert terminal == Completed()
    assert skip.reason is R.REDIRECT_REFUSED
    assert skip.message.startswith("範囲外へ転送された: ")
    assert web.requested_paths == ["/docs/", "/docs/a"]
    assert "S3CRET" not in skip.message
    assert "S3CRET" not in caplog.text


def test_a_redirect_to_the_login_page_is_skipped_as_access_denied() -> None:
    pages = {"/": html("/a"), "/a": redirect("http://sso.example/login?back=a")}
    with site(pages) as web:
        connector = create_connector(web, login_url_prefixes=["http://sso.example/login"])
        _, [skip], terminal = drain_all(connector.enumerate())

    assert terminal == Completed()
    assert skip.reason is R.ACCESS_DENIED
    assert skip.message.startswith("ログイン画面へ転送された: ")


def test_a_start_url_redirected_to_the_login_page_is_access_denied() -> None:
    with site({"/": redirect("/login")}) as web:
        connector = create_connector(web, login_url_prefixes=[web.url("/login")])
        error = enumeration_failure(connector)

    assert error.category is C.SOURCE_ACCESS_DENIED
    assert web.requested_paths == ["/"]


def test_an_out_of_scope_redirect_target_is_not_requested() -> None:
    pages = {"/docs/": html("/docs/a"), "/docs/a": redirect("/private/b"), "/private/b": html()}
    with site(pages) as web:
        _, [skip], terminal = drain_all(create_connector(web, "/docs/").enumerate())

    assert (skip.reason, terminal) == (R.REDIRECT_REFUSED, Completed())
    assert web.requested_paths == ["/docs/", "/docs/a"]


def test_too_many_redirects_are_skipped() -> None:
    pages = {f"/r{index}": redirect(f"/r{index + 1}") for index in range(4)}
    with site({"/": html("/r0"), **pages}) as web:
        connector = create_connector(web, settings={"max_redirects": 2})
        _, [skip], terminal = drain_all(connector.enumerate())

    assert (skip.reason, terminal) == (R.REDIRECT_REFUSED, Completed())
    assert "回数が上限を超えた" in skip.message
    assert web.requested_paths == ["/", "/r0", "/r1", "/r2"]


def test_a_redirect_to_a_processed_url_is_not_a_loop() -> None:
    pages = {"/": html("/a", "/b"), "/a": html(), "/b": redirect("/a")}
    with site(pages) as web:
        found = enumerate_paths(web, create_connector(web))

    assert found == ["/", "/a"]


def test_an_html_page_over_the_limit_is_skipped() -> None:
    pages = {"/": html("/a"), "/a": reply(b"x" * 2000)}
    with site(pages) as web:
        connector = create_connector(web, settings={"max_body_bytes": 1000})
        _, [skip], terminal = drain_all(connector.enumerate())

    assert (skip.reason, terminal) == (R.UNPARSABLE, Completed())
    assert "HTML が上限を超えリンクを抽出できない" in skip.message


def test_a_truncated_page_is_retried_and_then_skipped() -> None:
    broken = reply(b"abc", headers=("Content-Length: 30",), content_length=False)
    with site({"/": html("/a"), "/a": broken}) as web:
        _, [skip], terminal = drain_all(create_connector(web).enumerate())

    assert (skip.reason, terminal) == (R.UNREACHABLE, Completed())
    assert "再試行の上限" in skip.message
    assert web.requested_paths == ["/", "/a", "/a", "/a"]


def test_temporary_failures_are_retried_without_counting_against_max_pages() -> None:
    unavailable = error_status("503 Service Unavailable")
    pages = {
        "/": html("/a"),
        "/a": in_turn(unavailable, error_status("429 Too Many Requests"), html()),
    }
    with site(pages) as web:
        found = enumerate_paths(web, create_connector(web, max_pages=2))

    assert found == ["/", "/a"]
    assert web.requested_paths == ["/", "/a", "/a", "/a"]


def test_a_retry_after_over_the_limit_is_skipped_without_retrying() -> None:
    limited = error_status("429 Too Many Requests", headers=("Retry-After: 3600",))
    with site({"/": html("/a"), "/a": limited}) as web:
        _, [skip], terminal = drain_all(create_connector(web).enumerate())

    assert (skip.reason, terminal) == (R.UNREACHABLE, Completed())
    assert web.requested_paths == ["/", "/a"]


def test_an_unexpected_exception_does_not_let_the_stream_continue(monkeypatch) -> None:
    def broken(*args, **kwargs):
        raise KeyError("boom")

    with site({"/": html("/a"), "/a": html()}) as web:
        stream = create_connector(web).enumerate()
        monkeypatch.setattr("loreley_crawler.connectors.web.enumeration.build_document", broken)
        with pytest.raises(KeyError):
            stream.next()
        monkeypatch.undo()
        with pytest.raises(KeyError):
            stream.next()

    assert web.requested_paths == ["/"]


# --- 範囲と対象外 ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "status", ["404 Not Found", "410 Gone", "400 Bad Request", "451 Unavailable", "204 No Content"]
)
def test_a_missing_page_is_not_a_document(status: str) -> None:
    pages = {"/": html("/a", "/b"), "/a": error_status(status), "/b": html()}
    with site(pages) as web:
        found = enumerate_paths(web, create_connector(web))

    assert found == ["/", "/b"]


def test_warns_about_other_client_errors_with_the_display_url(caplog) -> None:
    caplog.set_level(logging.INFO)
    pages = {"/": html("/a?q=hidden-value"), "/a?q=hidden-value": error_status("400 Bad Request")}
    with site(pages) as web:
        enumerate_paths(web, create_connector(web))

    warnings = web_log_messages(caplog.records, logging.WARNING)
    assert warnings == [f"文書にしない(HTTP 400): {web.url('/a?…')}"]
    assert "hidden-value" not in caplog.text


def test_does_not_request_links_out_of_scope_or_with_excluded_extensions() -> None:
    pages = {
        "/docs/": html(
            "/docs/a",
            "/other",
            "http://elsewhere.example/",
            "/docs/skip/x",
            "/docs/logo.png",
            "mailto:someone@example.com",
        ),
        "/docs/a": html(),
    }
    with site(pages) as web:
        connector = create_connector(web, "/docs/", exclude_prefixes=[web.url("/docs/skip/")])
        found = enumerate_paths(web, connector)

    assert found == ["/docs/", "/docs/a"]
    assert web.requested_paths == ["/docs/", "/docs/a"]


def test_counts_the_urls_excluded_for_credentials_once_each(caplog) -> None:
    caplog.set_level(logging.INFO)
    pages = {
        "/": html("/a", "/f?token=secret-1", "/g;password=secret-2"),
        "/a": html("/f?token=secret-1", "/h?x-amz-signature=secret-3"),
    }
    with site(pages) as web:
        _refs, terminal = drain(create_connector(web).enumerate())

    assert terminal == Completed(secret_url_excluded_count=3)
    assert web.requested_paths == ["/", "/a"]
    assert "認証値で範囲外=3" in caplog.text
    assert "secret-" not in caplog.text


def test_removes_session_ids_and_lists_each_page_once(caplog) -> None:
    caplog.set_level(logging.INFO)
    pages = {
        "/": html("/a;jsessionid=AAA", "/b?PHPSESSID=BBB"),
        "/a": html("/b?PHPSESSID=CCC", "/;jsessionid=DDD"),
        "/b": html("/a;jsessionid=EEE"),
    }
    with site(pages) as web:
        found = enumerate_paths(web, create_connector(web))

    assert found == ["/", "/a", "/b"]
    assert web.requested_paths == ["/", "/a", "/b"]
    assert "セッション ID を除去=3" in caplog.text
    assert not any(value in caplog.text for value in ("AAA", "BBB", "CCC", "DDD", "EEE"))


def test_does_not_request_links_with_a_session_id_beside_a_semicolon(caplog) -> None:
    caplog.set_level(logging.DEBUG)
    pages = {
        "/": html(
            "/a?x=1;jsessionid=secret-1",
            "/b?session=secret-2;x=1",
            "/c?x=1;%6Asessionid=secret-3",
            "/d?x=1;y=2",
        ),
        "/d?x=1;y=2": html(),
    }
    with site(pages) as web:
        refs, terminal = drain(create_connector(web).enumerate())

    assert terminal == Completed(secret_url_excluded_count=3)
    assert [ref.external_id for ref in refs] == [web.url("/"), web.url("/d?x=1;y=2")]
    assert web.requested_paths == ["/", "/d?x=1;y=2"]
    assert "secret-" not in caplog.text


def test_a_robots_txt_redirect_to_a_url_with_a_secret_fails_without_showing_it(caplog) -> None:
    caplog.set_level(logging.DEBUG)
    pages = {"/robots.txt": redirect("/static/robots.txt?token=S3CRET"), "/": html()}
    with site(pages) as web:
        error = enumeration_failure(create_connector(web))

    assert "秘密情報を含みうる URL への転送" in error.message
    assert web.all_requested_paths == ["/robots.txt"]
    assert "S3CRET" not in error.message
    assert "S3CRET" not in caplog.text


def test_follows_meta_refresh_and_frames_but_not_other_schemes() -> None:
    body = (
        '<html><head><meta http-equiv="Refresh" content="0; url=/a"></head>'
        '<frameset><frame src="/b"></frameset></html>'
    )
    with site({"/": reply(body), "/a": html(), "/b": html()}) as web:
        found = enumerate_paths(web, create_connector(web))

    assert sorted(found) == ["/", "/a", "/b"]


@pytest.mark.parametrize(
    ("base", "expected"),
    [
        ("/other/", "/other/page"),
        ("relative/", "/docs/relative/page"),
        # ブラウザが無視する `<base href>` は、ページの URL を基準にする。
        ("data:text/html,x", "/docs/page"),
        ("javascript:void(0)", "/docs/page"),
        ("http://[broken", "/docs/page"),
        ("http://site.test:abc/", "/docs/page"),
    ],
)
def test_resolves_links_against_the_base_element(base: str, expected: str) -> None:
    pages = {"/docs/": html("page", head=f'<base href="{base}">'), expected: html()}
    with site(pages) as web:
        connector = create_connector(web, "/docs/", include_prefixes=[web.url("/")])
        found = enumerate_paths(web, connector)

    assert found == ["/docs/", expected]


@pytest.mark.parametrize(
    "base",
    [
        "ftp://site.test/x/",
        "mailto:someone@example.com",
        "http://bücher.example/",
        "http://user@site.test/",
        "..;x=1/",
    ],
)
def test_a_base_that_cannot_be_crawled_leaves_out_relative_links_only(base: str) -> None:
    with site({"/abs": html()}) as web:
        links = ("page", "", "#top", "?q=1", "/root", web.url("/abs"))
        web.pages["/docs/"] = html(*links, head=f'<base href="{base}">')
        connector = create_connector(web, "/docs/", include_prefixes=[web.url("/")])
        found = enumerate_paths(web, connector)

    assert found == ["/docs/", "/abs"]
    assert web.requested_paths == ["/docs/", "/abs"]


def test_a_base_on_another_host_takes_relative_links_out_of_scope() -> None:
    pages = {"/": html("page", head='<base href="http://elsewhere.example/">')}
    with site(pages) as web:
        found = enumerate_paths(web, create_connector(web))

    assert found == ["/"]
    assert web.requested_paths == ["/"]


# --- robots -------------------------------------------------------------------------------------


def test_robots_excludes_pages_before_they_are_requested_or_counted() -> None:
    pages = {
        "/robots.txt": robots("User-agent: *\nDisallow: /private\n"),
        "/": html("/private/a", "/b"),
        "/b": html(),
    }
    with site(pages) as web:
        found = enumerate_paths(web, create_connector(web, max_pages=2))

    assert found == ["/", "/b"]
    assert web.requested_paths == ["/", "/b"]


def test_a_redirect_to_a_page_robots_disallows_leaves_the_page_out(caplog) -> None:
    caplog.set_level(logging.INFO)
    pages = {
        "/robots.txt": robots("User-agent: *\nDisallow: /private\n"),
        "/": html("/a", "/b"),
        "/a": redirect("/private/x"),
        "/b": html(),
    }
    with site(pages) as web:
        found = enumerate_paths(web, create_connector(web))

    assert found == ["/", "/b"]
    assert web.requested_paths == ["/", "/a", "/b"]
    assert "robots で除外=1" in caplog.text


@pytest.mark.parametrize(
    ("start_page", "requested"),
    [(None, []), (redirect("/private/x"), ["/s"])],
    ids=["denied", "redirected-to-denied"],
)
def test_a_start_url_that_robots_disallows_fails_the_enumeration(start_page, requested) -> None:
    disallowed = "/s" if start_page is None else "/private"
    pages = {"/robots.txt": robots(f"User-agent: *\nDisallow: {disallowed}\n")}
    pages["/s"] = start_page or html()
    with site(pages) as web:
        error = enumeration_failure(create_connector(web, "/s", include_prefixes=[web.url("/")]))

    assert error.category is C.SOURCE_ACCESS_DENIED
    assert "robots.txt で拒否された" in error.message
    assert web.requested_paths == requested


def test_an_unavailable_robots_txt_fails_the_enumeration() -> None:
    pages = {"/robots.txt": error_status("500 Internal Server Error"), "/": html()}
    with site(pages) as web:
        error = enumeration_failure(create_connector(web))

    assert error.category is C.SOURCE_UNREACHABLE
    assert "robots.txt を取得できない" in error.message
    assert web.requested_paths == []


def test_an_unavailable_robots_txt_of_a_redirect_target_is_skipped() -> None:
    def robots_of(exchange) -> None:
        is_other = exchange.request.headers["Host"].startswith("other.test")
        status = "500 Internal Server Error" if is_other else "404 Not Found"
        error_status(status)(exchange)

    with site({"/robots.txt": robots_of, "/": html("/a")}) as web:
        web.pages["/a"] = redirect(web.url("/x", host="other.test"))
        include = [web.url("/"), web.url("/", host="other.test")]
        connector = create_connector(web, include_prefixes=include)
        _, [skip], terminal = drain_all(connector.enumerate())

    assert (skip.reason, terminal) == (R.ROBOTS_UNAVAILABLE, Completed())
    assert "robots.txt を取得できない" in skip.message
    assert skip.display_name == web.url("/a")
    assert web.requested_paths == ["/", "/a"]


def test_the_robots_txt_of_a_redirect_target_is_retried() -> None:
    of_other_host = in_turn(error_status("503 Service Unavailable"), robots(""))

    def robots_of(exchange) -> None:
        is_other = exchange.request.headers["Host"].startswith("other.test")
        (of_other_host if is_other else error_status("404 Not Found"))(exchange)

    with site({"/robots.txt": robots_of, "/": html("/a"), "/x": html()}) as web:
        web.pages["/a"] = redirect(web.url("/x", host="other.test"))
        include = [web.url("/"), web.url("/", host="other.test")]
        refs, terminal = drain(create_connector(web, include_prefixes=include).enumerate())

    assert isinstance(terminal, Completed), terminal
    assert [ref.external_id for ref in refs] == [web.url("/"), web.url("/x", host="other.test")]
    assert web.all_requested_paths == [
        "/robots.txt",
        "/",
        "/a",
        "/robots.txt",
        "/robots.txt",
        "/x",
    ]


def test_robots_rules_are_kept_per_origin_and_not_per_host() -> None:
    first_pages = {"/robots.txt": robots("User-agent: *\nDisallow: /a-only\n"), "/b-only": html()}
    second_pages = {"/robots.txt": robots("User-agent: *\nDisallow: /b-only\n"), "/a-only": html()}
    # 同じホストで、ポートだけが違う 2 つのサイト。
    with site(first_pages) as first, site(second_pages) as second:
        first.pages["/"] = html("/a-only", "/b-only", second.url("/a-only"), second.url("/b-only"))
        include = [first.url("/"), second.url("/")]
        _refs, terminal = drain(create_connector(first, include_prefixes=include).enumerate())

    assert isinstance(terminal, Completed), terminal
    assert first.requested_paths == ["/", "/b-only"]
    assert second.requested_paths == ["/a-only"]


@pytest.mark.parametrize(
    ("page", "expected"),
    [
        (html("/b", head='<meta name="robots" content="noindex">'), ["/", "/b"]),
        (html("/b", head='<meta name="loreley-crawler" content="none">'), ["/"]),
        (html("/b", head='<meta name="robots" content="nofollow">'), ["/", "/a"]),
        (html("/b", headers=("X-Robots-Tag: noindex",)), ["/", "/b"]),
        (html("/b", headers=("X-Robots-Tag: loreley-crawler: nofollow",)), ["/", "/a"]),
        (html("/b", headers=("X-Robots-Tag: otherbot: none",)), ["/", "/a", "/b"]),
    ],
)
def test_page_directives_control_documents_and_links(page, expected: list[str]) -> None:
    pages = {"/": html("/a"), "/a": page, "/b": html()}
    with site(pages) as web:
        found = enumerate_paths(web, create_connector(web))

    assert found == expected


@pytest.mark.parametrize("content_type", ["application/pdf", "text/csv"])
def test_x_robots_tag_noindex_applies_to_non_html_documents(content_type: str) -> None:
    hidden = reply(b"a,b", content_type=content_type, headers=("X-Robots-Tag: noindex",))
    with site({"/": html("/a"), "/a": hidden}) as web:
        found = enumerate_paths(web, create_connector(web))

    assert found == ["/"]


def test_obey_robots_false_ignores_robots_txt_and_page_directives() -> None:
    pages = {
        "/robots.txt": robots("User-agent: *\nDisallow: /\n"),
        "/": html("/a", head='<meta name="robots" content="none">'),
        "/a": html(headers=("X-Robots-Tag: noindex",)),
    }
    with site(pages) as web:
        found = enumerate_paths(web, create_connector(web, obey_robots=False))

    assert found == ["/", "/a"]
    assert "/robots.txt" not in web.all_requested_paths


# --- 文書の種類 ---------------------------------------------------------------------------------


def test_lists_target_mime_types_without_reading_bodies_that_are_not_html() -> None:
    # 本文は申告より短い。読んでいれば途中切断になる。
    unread = reply(
        b"", content_type="application/pdf", headers=("Content-Length: 500",), content_length=False
    )
    pages = {
        "/": html("/a.pdf", "/b", "/c.md", "/d", "/e"),
        "/a.pdf": unread,
        "/b": reply("text", content_type="text/plain"),
        "/c.md": reply("# md", content_type=None),
        "/d": reply(b"GIF89a", content_type="image/gif"),
        "/e": reply('<a href="/f">x</a>', content_type="application/xml"),
    }
    with site(pages) as web:
        refs, terminal = drain(create_connector(web).enumerate())

    assert isinstance(terminal, Completed)
    hints = {ref.external_id.removeprefix(web.url("")): ref.size_hint for ref in refs}
    assert set(hints) == {"/", "/a.pdf", "/b", "/c.md"}
    assert hints["/a.pdf"] == 500
    assert hints["/b"] is None
    assert hints["/"] is not None
    assert "/f" not in web.requested_paths


@pytest.mark.parametrize(
    ("path", "content_type"),
    [
        ("/a.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        ("/a.xlsx", "application/octet-stream"),
        ("/a.pptx", "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
        ("/a.csv", "text/csv"),
        ("/a.tsv", "text/plain"),
    ],
)
def test_lists_office_and_delimited_documents_without_reading_their_bodies(
    path: str, content_type: str
) -> None:
    # 本文は申告より短い。読んでいれば途中切断になる。
    unread = reply(
        b"", content_type=content_type, headers=("Content-Length: 500",), content_length=False
    )
    with site({"/": html(path), path: unread}) as web:
        found = enumerate_paths(web, create_connector(web))

    assert found == ["/", path]


def test_a_compressed_pdf_has_no_size_hint() -> None:
    # `Content-Length` は圧縮後の大きさなので、原本の大きさの見積もりに使えない。
    pdf = reply(
        gzip.compress(b"%PDF-1.7"),
        content_type="application/pdf",
        headers=("Content-Encoding: gzip",),
    )
    with site({"/": html("/a.pdf"), "/a.pdf": pdf}) as web:
        refs, terminal = drain(create_connector(web).enumerate())

    assert isinstance(terminal, Completed), terminal
    assert refs[1].external_id == web.url("/a.pdf")
    assert refs[1].size_hint is None


def test_a_ref_carries_the_normalized_final_url() -> None:
    with site({"/": html("/%7Ea"), "/~a": html()}) as web:
        refs, _ = drain(create_connector(web).enumerate())

    assert refs[1] == DocumentRef(
        web.url("/~a"), web.url("/~a"), refs[1].size_hint, display_name=web.url("/~a")
    )


# --- max_pages での打ち切り(6.8) --------------------------------------------------------------


def test_reaching_max_pages_completes_with_the_limit_and_stays_completed() -> None:
    pages = {"/": html("/a", "/b"), "/a": html(), "/b": html()}
    with site(pages) as web:
        stream = create_connector(web, max_pages=2).enumerate()
        refs, terminal = drain(stream)
        again = stream.next()

    assert terminal == Completed(truncated_at_page_limit=2)
    assert again is terminal
    assert paths_of(web, refs) == ["/", "/a"]
    assert web.requested_paths == ["/", "/a"]


@pytest.mark.parametrize(
    "pages",
    [
        {"/": html("/a"), "/a": html("/")},
        # 予算の外に残るのは、転送で処理済みになった URL だけ。
        {"/": html("/a", "/b"), "/a": redirect("/b"), "/b": html()},
    ],
    ids=["exactly-max-pages", "only-processed-urls-left"],
)
def test_nothing_left_to_request_at_max_pages_is_a_normal_completion(pages) -> None:
    with site(pages) as web:
        _refs, terminal = drain(create_connector(web, max_pages=2).enumerate())

    assert terminal == Completed()


def test_many_more_discovered_urls_than_max_pages_do_not_fail_the_enumeration() -> None:
    links = [f"/p{index}" for index in range(50)]
    with site({"/": html(*links), **{link: html() for link in links}}) as web:
        refs, terminal = drain(create_connector(web, max_pages=2).enumerate())

    assert terminal == Completed(truncated_at_page_limit=2)
    assert paths_of(web, refs) == ["/", "/p0"]


def test_the_remembered_urls_are_released_when_the_enumeration_completes() -> None:
    pages = {"/": html("/a", "/b"), "/a": html(), "/b": html()}
    with site(pages) as web:
        stream = create_connector(web, max_pages=2).enumerate()
        _refs, terminal = drain(stream)

        # 外からは観測できないので、内部の状態を見る。
        assert not (stream._frontier or stream._discovered or stream._processed)
        assert stream.next() == terminal


def test_urls_waiting_ahead_do_not_push_out_a_url_that_fits_within_max_pages() -> None:
    # robots で拒否される URL が大量に先に並んでも、後から見つけた URL を捨てない。
    links = [f"/private/{index}" for index in range(50)]
    pages = {
        "/robots.txt": robots("User-agent: *\nDisallow: /private\n"),
        "/": html(*links, "/a"),
        "/a": html(),
    }
    with site(pages) as web:
        refs, terminal = drain(create_connector(web, max_pages=2).enumerate())

    assert terminal == Completed()
    assert paths_of(web, refs) == ["/", "/a"]


def test_a_truncated_completion_still_counts_the_urls_excluded_for_credentials() -> None:
    with site({"/": html("/a", "/b?token=x"), "/a": html()}) as web:
        _refs, terminal = drain(create_connector(web, max_pages=1).enumerate())

    assert terminal == Completed(secret_url_excluded_count=1, truncated_at_page_limit=1)


# `max_pages` に数える URL ごとの要求(`/a` は、frontier で待つ `/c` へ転送される)。
REQUESTS_PER_COUNTED_URL = [["/"], ["/a", "/c"], ["/b"], ["/e"], ["/d"]]


@pytest.mark.parametrize("max_pages", range(1, len(REQUESTS_PER_COUNTED_URL) + 2))
def test_max_pages_only_cuts_the_tail_of_the_requests(max_pages: int) -> None:
    pages = {
        "/robots.txt": robots("User-agent: *\nDisallow: /private\n"),
        "/": html("/private/x", "/a", "/b", "/c"),
        "/a": redirect("/c"),
        "/b": html("/private/y", "/d"),
        "/c": html("/e"),
        "/d": html(),
        "/e": html(),
    }
    with site(pages) as web:
        _refs, terminal = drain(create_connector(web, max_pages=max_pages).enumerate())

    expected = [path for paths in REQUESTS_PER_COUNTED_URL[:max_pages] for path in paths]
    assert web.requested_paths == expected
    is_truncated = max_pages < len(REQUESTS_PER_COUNTED_URL)
    assert terminal == Completed(truncated_at_page_limit=max_pages if is_truncated else None)


def test_start_urls_beyond_max_pages_are_left_without_reading_their_robots_txt() -> None:
    with site({f"/s{index}": html() for index in range(1, 6)}) as web:
        start_urls = [web.url("/s1"), web.url("/s2")]
        start_urls += [web.url(f"/s{index}", host="other.test") for index in range(3, 6)]
        connector = create_connector(web, start_urls=start_urls, max_pages=2)
        refs, terminal = drain(connector.enumerate())

    assert terminal == Completed(truncated_at_page_limit=2)
    assert [ref.external_id for ref in refs] == start_urls[:2]
    assert web.all_requested_paths == ["/robots.txt", "/s1", "/s2"]


def test_no_robots_txt_is_requested_after_max_pages() -> None:
    def robots_of(exchange) -> None:
        is_other = exchange.request.headers["Host"].startswith("other.test")
        status = "500 Internal Server Error" if is_other else "404 Not Found"
        error_status(status)(exchange)

    with site({"/robots.txt": robots_of}) as web:
        web.pages["/"] = html(web.url("/x", host="other.test"))
        include = [web.url("/"), web.url("/", host="other.test")]
        connector = create_connector(web, include_prefixes=include, max_pages=1)
        _refs, terminal = drain(connector.enumerate())

    assert terminal == Completed(truncated_at_page_limit=1)
    assert web.all_requested_paths == ["/robots.txt", "/"]


def test_only_urls_robots_disallows_left_at_max_pages_still_counts_as_truncated() -> None:
    # 予算を使い切った後は robots を判定しないので、表示は「上限に達した」側に倒れる。
    pages = {
        "/robots.txt": robots("User-agent: *\nDisallow: /private\n"),
        "/": html("/a", "/private/x"),
        "/a": html(),
    }
    with site(pages) as web:
        _refs, terminal = drain(create_connector(web, max_pages=2).enumerate())

    assert terminal == Completed(truncated_at_page_limit=2)


def test_a_skipped_page_counts_against_max_pages_and_can_be_truncated_too() -> None:
    pages = {"/": html("/a", "/b"), "/a": error_status("500 Internal Server Error"), "/b": html()}
    with site(pages) as web:
        refs, [skip], terminal = drain_all(create_connector(web, max_pages=2).enumerate())

    assert terminal == Completed(truncated_at_page_limit=2)
    assert paths_of(web, refs) == ["/"]
    assert skip.reason is R.UNREACHABLE
    assert web.requested_paths == ["/", "/a"]


@pytest.mark.parametrize(
    ("max_pages", "logged"), [(1, "上限で打ち切り=max_pages=1"), (2, "上限で打ち切り=なし")]
)
def test_logs_whether_the_enumeration_was_truncated(max_pages: int, logged: str, caplog) -> None:
    caplog.set_level(logging.INFO)
    with site({"/": html("/a"), "/a": html()}) as web:
        drain(create_connector(web, max_pages=max_pages).enumerate())

    assert form_rule_log(caplog).endswith(logged)


# --- 形の規則の件数(CW-P-61) -----------------------------------------------------------------

LONG_PATH = "/long/" + "x" * 2100
DEEP_PATH = "/" + "/".join(f"s{index}" for index in range(33))
REPEATED_PATH = "/r/r/r/r"
# 長さ・セグメント数・繰り返しのすべてに当たる。表の順で最初の「長さ」に数える。
ALL_RULES_PATH = "/" + "/".join(["y" * 80] * 40)


def form_rule_log(caplog) -> str:
    [message] = [
        message
        for message in web_log_messages(caplog.records)
        if message.startswith("列挙を終えた")
    ]
    return message


def test_logs_the_urls_excluded_by_the_form_rules_once_each_without_urls(caplog) -> None:
    caplog.set_level(logging.INFO)
    links = (LONG_PATH, DEEP_PATH, REPEATED_PATH, ALL_RULES_PATH)
    pages = {"/": html(*links, "/a"), "/a": html(*links)}
    with site(pages) as web:
        enumerate_paths(web, create_connector(web))

    message = form_rule_log(caplog)
    assert message.startswith("列挙を終えた(Completed)")
    assert "長さで範囲外=2 セグメント数で範囲外=1 繰り返しで範囲外=1 リトライ" in message
    assert "xxx" not in message and "s32" not in message
    assert web.requested_paths == ["/", "/a"]


def test_logs_the_summary_once_when_the_enumeration_fails(caplog) -> None:
    caplog.set_level(logging.INFO)
    with site({"/": html(DEEP_PATH), "/a": error_status("403 Forbidden")}) as web:
        stream = create_connector(web, "/", "/a").enumerate()
        drain(stream)
        drain(stream)
        stream.close()

    message = form_rule_log(caplog)
    assert message.startswith("列挙を終えた(ConnectorError)")
    assert "セグメント数で範囲外=1" in message


def test_logs_the_summary_once_when_the_stream_is_closed_midway(caplog) -> None:
    caplog.set_level(logging.INFO)
    with site({"/": html(DEEP_PATH, "/a"), "/a": html()}) as web:
        connector = create_connector(web)
        stream = connector.enumerate()
        stream.next()
        stream.close()
        connector.close()

    message = form_rule_log(caplog)
    assert message.startswith("列挙を終えた(closed)")
    assert "セグメント数で範囲外=1" in message


def test_logs_the_number_of_missing_pages(caplog) -> None:
    caplog.set_level(logging.INFO)
    pages = {
        "/": html("/a", "/b", "/c"),
        "/a": error_status("404 Not Found"),
        "/b": error_status("410 Gone"),
        "/c": error_status("451 Unavailable"),
    }
    with site(pages) as web:
        enumerate_paths(web, create_connector(web))

    assert "404・410=2 " in form_rule_log(caplog)


def test_logs_the_start_of_the_enumeration(caplog) -> None:
    caplog.set_level(logging.INFO)
    with site({"/": html()}) as web:
        enumerate_paths(web, create_connector(web, max_pages=7))

    assert "列挙を始める: 起点=1 max_pages=7 obey_robots=True" in web_log_messages(caplog.records)


def test_the_counter_counts_duplicates_only_after_it_stops_remembering() -> None:
    counter = DistinctUrlCounter(max_remembered=2)
    for url in ("a", "b", "a", "b"):
        counter.add(url, Exclusion.URL_TOO_LONG)
    assert (counter.counts.total(), counter.includes_duplicates) == (2, False)

    for url in ("c", "c", "a"):
        counter.add(url, Exclusion.REPEATED_SEGMENT)

    assert counter.counts == {Exclusion.URL_TOO_LONG: 2, Exclusion.REPEATED_SEGMENT: 2}
    assert counter.includes_duplicates


def test_the_log_marks_counts_that_may_include_duplicates(caplog, monkeypatch) -> None:
    caplog.set_level(logging.INFO)
    monkeypatch.setattr(
        "loreley_crawler.connectors.web.enumeration.DistinctUrlCounter.__init__.__kwdefaults__",
        {"max_remembered": 0},
    )
    with site({"/": html(DEEP_PATH)}) as web:
        enumerate_paths(web, create_connector(web))

    assert "繰り返しで範囲外=0(上限後は重複を含む)" in form_rule_log(caplog)


def test_the_host_name_is_used_for_the_requests() -> None:
    with site({"/": html()}) as web:
        enumerate_paths(web, create_connector(web))

    assert {request.headers["Host"] for request in web.server.requests} == {
        f"{HOST}:{web.server.port}"
    }
