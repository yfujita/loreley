"""CIT-70〜CIT-76: Web Connector の列挙の失敗と、リトライ・上限・期限(connector-web 13.4)。

目的:
    列挙が不完全に終わったとき(一時的でない障害、範囲外への転送、上限への到達)に、ジョブが
    `failed` になって既存の文書が削除されないことと、一時的な障害はリトライで回復することを、
    実 Indexer とテスト用の HTTP サーバで確かめる。

    「削除されない」は、全文書を期限切れにしてから失敗するクロールを実行して確かめる
    (期限内の文書は、列挙が誤って完了しても削除されないので、確認にならない)。

参照する設計書の章:
    - connector-web-v0.4.md 6.3(robots)、6.5(上限)、7.3〜7.6(ペーシング・期限・リトライ・
      リダイレクト)、8章(判定表)、13.4(結合テストのケース 5〜7・9・10・14・18)

扱うシナリオ: CIT-70(一時的な失敗)、CIT-71(継続的な失敗)、CIT-72(`Retry-After`)、
CIT-73(範囲外への転送・ループ)、CIT-74(robots.txt)、CIT-75(`max_pages`)、CIT-76(期限)
"""

import pytest

from support import CrawlerApi, OpenSearchProbe, poll_until, run_crawl
from web_support import (
    OTHER_HOST,
    ROBOTS_HOST,
    Response,
    WebSite,
    assert_nothing_was_deleted,
    expire_documents,
    html_page,
    indexed_documents,
    redirect,
    register_web_source,
    respond,
    run_crawl_that_fails,
    update_web_source,
)

# compose.test.yaml の値(受信のタイムアウト 3 秒 < 遅い応答 < 1 要求の期限 10 秒)。
SLOW_RESPONSE_SECONDS = 5.0
REQUEST_DEADLINE_SECONDS = 10.0
# 最初の 1 回を含む試行の回数(Crawler の既定)。
MAX_ATTEMPTS = 3


def _crawl_three_pages(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite
) -> set[str]:
    """起点と 2 ページのサイトを 1 回クロールし、全文書を期限切れにする。文書 ID を返す。"""
    web_site.define("index.html", html_page("a.html", "b.html"))
    web_site.define("a.html", html_page(text="page a"))
    web_site.define("b.html", html_page(text="page b"))
    register_web_source(crawler_api, web_site.source_id, [web_site.url("index.html")])
    run_crawl(crawler_api, opensearch, web_site.source_id)
    assert expire_documents(opensearch, web_site.source_id) == 3
    return opensearch.source_document_ids(web_site.source_id)


def test_transient_failures_during_the_enumeration_are_retried(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 5)
    503 を 1 回返して回復するページと、本文を `Content-Length` に満たないまま 1 回切るページが、
    列挙中のリトライで取れて、ジョブが `succeeded` になること。

    【期待する結果とその根拠】
    どちらも 2 回要求され、3 件が作られる(7.5 の表)。
    """
    web_site.define("index.html", html_page("unavailable.html", "truncated.html"))
    web_site.define("unavailable.html", respond(503), html_page(text="recovered"))
    truncated = html_page(text="truncated page", truncate=True)
    web_site.define("truncated.html", truncated, html_page(text="whole page"))
    register_web_source(crawler_api, source_id, [web_site.url("index.html")])

    job = run_crawl(crawler_api, opensearch, source_id)

    assert job["registration"]["created_count"] == 3, job["registration"]
    for name in ("unavailable.html", "truncated.html"):
        assert len(web_site.requests_to(name)) == 2, name


@pytest.mark.parametrize(
    ("failure", "detail", "attempts"),
    [
        pytest.param(respond(503), "HTTP 503", MAX_ATTEMPTS, id="503-continues"),
        pytest.param(respond(403), "HTTP 403", 1, id="403-in-scope"),
        pytest.param(
            html_page(delay_secs=SLOW_RESPONSE_SECONDS), "timeout", MAX_ATTEMPTS, id="timeout"
        ),
    ],
)
def test_a_persistent_failure_fails_the_job_and_deletes_nothing(
    crawler_api: CrawlerApi,
    opensearch: OpenSearchProbe,
    web_site: WebSite,
    source_id: str,
    failure: Response,
    detail: str,
    attempts: int,
) -> None:
    """【何を確認するか】(ケース 6)
    範囲内のページが 503 を返し続ける・403・タイムアウトのとき、ジョブが `failed` になり、期限切れの
    既存の文書が削除されないこと。

    【期待する結果とその根拠】
    列挙の失敗(`enumeration_incomplete`。8.2)。503 とタイムアウトは 3 回まで試し、403 は
    リトライしない(7.5)。
    """
    document_ids = _crawl_three_pages(crawler_api, opensearch, web_site)
    web_site.define("b.html", failure)
    requests_before = len(web_site.requests_to("b.html"))

    job = run_crawl_that_fails(
        crawler_api, opensearch, source_id, "enumeration_incomplete:", detail
    )

    assert len(web_site.requests_to("b.html")) - requests_before == attempts
    assert_nothing_was_deleted(opensearch, job, document_ids)


def test_retry_after_of_a_429_is_waited_before_the_next_request(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 7)
    429 と `Retry-After: 2` を受けると、2 秒以上待ってから同じページを要求し、成功すること。

    【期待する結果とその根拠】
    待ちは `Retry-After` とバックオフの大きい方(7.3・7.5)。要求の間隔はサーバの時計で測る。
    """
    web_site.define("index.html", html_page("busy.html"))
    web_site.define(
        "busy.html", respond(429, headers={"Retry-After": "2"}), html_page(text="served")
    )
    register_web_source(crawler_api, source_id, [web_site.url("index.html")])

    job = run_crawl(crawler_api, opensearch, source_id)

    assert job["registration"]["created_count"] == 2, job["registration"]
    first, second = web_site.requests_to("busy.html")
    waited_secs = second["received_at_secs"] - first["received_at_secs"]
    assert waited_secs >= 2.0, f"Retry-After must be honoured: waited {waited_secs}s"


@pytest.mark.parametrize(
    ("kind", "detail"),
    [("out_of_scope", "範囲外へ転送された"), ("loop", "リダイレクトがループした")],
    ids=["out_of_scope", "loop"],
)
def test_a_redirect_out_of_scope_or_in_a_loop_fails_the_job_and_deletes_nothing(
    crawler_api: CrawlerApi,
    opensearch: OpenSearchProbe,
    web_site: WebSite,
    source_id: str,
    kind: str,
    detail: str,
) -> None:
    """【何を確認するか】(ケース 9)
    範囲内のページが範囲外へ転送される(一時的な SSO の障害を模す)・リダイレクトがループすると、
    ジョブが `failed` になり、期限切れの既存の文書が削除されないこと。

    【期待する結果とその根拠】
    判定できないので列挙の失敗にする(8.2。確定 CW-K-15)。範囲外の転送先には通信しない(7.6)。
    """
    document_ids = _crawl_three_pages(crawler_api, opensearch, web_site)
    if kind == "out_of_scope":
        web_site.define("b.html", redirect(web_site.url("login", host=OTHER_HOST)))
    else:
        web_site.define("b.html", redirect("loop.html"))
        web_site.define("loop.html", redirect("b.html"))

    job = run_crawl_that_fails(
        crawler_api, opensearch, source_id, "enumeration_incomplete:", detail
    )

    assert not any(request["host"] == OTHER_HOST for request in web_site.requests())
    assert_nothing_was_deleted(opensearch, job, document_ids)


def test_pages_disallowed_by_robots_txt_are_not_requested(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 10 の拒否)
    robots.txt が拒否するページは要求せず、索引にも入れず、ジョブは `succeeded` になること。

    【期待する結果とその根拠】
    拒否は範囲外として扱い、`Failed` にしない(6.3。確定 CW-K-30)。
    """
    web_site.define_key(
        f"{ROBOTS_HOST}/robots.txt",
        respond(
            body=f"User-agent: *\nDisallow: {web_site.path('private/')}\n".encode(),
            content_type="text/plain",
        ),
    )
    web_site.define("index.html", html_page("public.html", "private/secret.html"))
    web_site.define("public.html", html_page(text="public"))
    web_site.define("private/secret.html", html_page(text="private"))
    start_url = web_site.url("index.html", host=ROBOTS_HOST)
    register_web_source(crawler_api, source_id, [start_url])

    job = run_crawl(crawler_api, opensearch, source_id)

    assert job["registration"]["enumerated_count"] == 2, job["registration"]
    assert set(indexed_documents(opensearch, source_id)) == {
        start_url,
        web_site.url("public.html", host=ROBOTS_HOST),
    }
    assert web_site.requests_to("public.html"), "the positive control: the requests are recorded"
    assert web_site.requests_to("private/secret.html") == []


def test_an_unavailable_robots_txt_fails_the_job_and_deletes_nothing(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 10 の 5xx)
    robots.txt が 503 を返し続けると、ジョブが `failed` になり、ページを要求せず、期限切れの既存の
    文書が削除されないこと。

    【期待する結果とその根拠】
    取得できない robots.txt を「全部拒否」にすると 0 件の完了になって削除が進むので、判定不能と
    して失敗にする(6.3)。
    """
    robots_key = f"{ROBOTS_HOST}/robots.txt"
    web_site.define_key(robots_key, respond(404))
    web_site.define("index.html", html_page("a.html"))
    web_site.define("a.html", html_page(text="page a"))
    register_web_source(crawler_api, source_id, [web_site.url("index.html", host=ROBOTS_HOST)])
    run_crawl(crawler_api, opensearch, source_id)
    assert expire_documents(opensearch, source_id) == 2
    document_ids = opensearch.source_document_ids(source_id)
    web_site.define_key(robots_key, respond(503))
    page_requests_before = len(web_site.requests())

    job = run_crawl_that_fails(
        crawler_api, opensearch, source_id, "source_unreachable:", "robots.txt を取得できない"
    )

    assert len(web_site.requests()) == page_requests_before, "no page may be requested"
    assert_nothing_was_deleted(opensearch, job, document_ids)


def test_reaching_max_pages_fails_the_job_and_deletes_nothing(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 14)
    `max_pages` に達するとジョブが `failed` になり、説明文に上限が示され、上限の外の期限切れの文書が
    削除されないこと。

    【期待する結果とその根拠】
    打ち切りは範囲の定義ではないので `Completed` にしない(6.5)。
    """
    start_urls = [web_site.url("index.html")]
    document_ids = _crawl_three_pages(crawler_api, opensearch, web_site)
    update_web_source(crawler_api, source_id, start_urls, max_pages=2)
    requests_before = len(web_site.requests())

    job = run_crawl_that_fails(
        crawler_api, opensearch, source_id, "enumeration_incomplete:", "ページ数の上限に達した"
    )

    assert len(web_site.requests()) - requests_before == 2
    assert_nothing_was_deleted(opensearch, job, document_ids)


def test_headers_sent_one_byte_at_a_time_are_cut_at_the_request_deadline(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 18。期限の保証の回帰。CW-U-22)
    終わらない応答ヘッダを 1 バイトずつ送るサーバへの要求が、Linux のコンテナで期限どおりに切れる
    こと。

    【前提と手順】
    起点の応答が、ヘッダを 0.5 秒ごとに 1 バイト送り続ける。受信は 1 回ごとには止まらないので、
    受信のタイムアウト(3 秒)では切れず、期限(10 秒)の `shutdown` だけが止められる。

    【期待する結果とその根拠】
    各試行は、サーバから見て期限 + 1 秒以内に切断される(7.4・18.4 の通過条件)。期限切れは
    リトライし、尽きたら起点は `source_unreachable`(8.1)。

    【fake では確認できず実機で確認する点】
    Linux で、別スレッドからの `shutdown` が受信待ちを戻すこと。
    """
    web_site.define("index.html", respond(trickle_interval_secs=0.5))
    register_web_source(crawler_api, source_id, [web_site.url("index.html")])

    run_crawl_that_fails(
        crawler_api,
        opensearch,
        source_id,
        "source_unreachable:",
        "request deadline exceeded",
    )

    requests = poll_until(
        web_site.requests,
        lambda found: all(request["closed_after_secs"] is not None for request in found),
        timeout_secs=5.0,
        poll_interval_secs=0.2,
        what="the crawler closing every slow connection",
    )
    assert len(requests) == MAX_ATTEMPTS, requests
    for request in requests:
        closed_after_secs = request["closed_after_secs"]
        # 下限は、期限より前の別の打ち切りで切れていないことの確認(サーバの計測の開始は接続の後)。
        assert REQUEST_DEADLINE_SECONDS - 1 <= closed_after_secs <= REQUEST_DEADLINE_SECONDS + 1, (
            f"each attempt must end at the deadline: {closed_after_secs}s"
        )
