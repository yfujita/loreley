"""CIT-70〜CIT-78: Web Connector の列挙の失敗と、リトライ・上限・期限(connector-web 13.4)。

目的:
    起点以外のページを判定できないときは、そのページだけを飛ばして列挙を続け、件数と対象がジョブ記録の
    警告に残ることと、一時的な障害はリトライで回復することを、実 Indexer とテスト用の HTTP サーバで
    確かめる。飛ばしたページの既存の文書は、通常の期限と割合ルールに従って削除されうる。起点の失敗と、
    失敗が続くときは、ジョブが `failed` になって何も削除されない。`max_pages` に達した列挙は、打ち切って
    完了し、通常の成功と同じように削除の判断が行われる。

    「削除されない」は、全文書を期限切れにしてから失敗するクロールを実行して確かめる
    (期限内の文書は、列挙が誤って完了しても削除されないので、確認にならない)。

参照する設計書の章:
    - connector-web-v0.4.md 6.3(robots)、7.3〜7.6(ペーシング・期限・リトライ・リダイレクト)、
      8章(判定表)、13.4(結合テストのケース 5〜7・9・10・18)
    - connector-web-v0.6.md 6.5・6.8(`max_pages` による打ち切り)、13.4(ケース 14a〜14d)
    - connector-web-v0.8.md 6.9(ページのスキップ)、8.2、13.4
    - crawler-architecture-v0.9.md 3.3.1(警告)、6.3(連続の上限)

扱うシナリオ: CIT-70(一時的な失敗)、CIT-71(継続的な失敗)、CIT-72(`Retry-After`)、
CIT-73(範囲外への転送・ループ)、CIT-74(robots.txt)、CIT-75(`max_pages`)、CIT-76(期限)、
CIT-77(飛ばしたページの文書の削除)、CIT-78(連続の失敗)
"""

import pytest

from support import (
    CrawlerApi,
    OpenSearchProbe,
    enumeration_skip_warning,
    poll_until,
    run_crawl,
)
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
# 列挙を打ち切る、連続の失敗の件数(Crawler の既定)。
CONSECUTIVE_SKIP_LIMIT = 20
# 起点と、起点からリンクする 4 ページ(上限の内と外に分けるサイト)。幅優先なので、この順に要求する。
FIVE_PAGES = ("index.html", "a.html", "b.html", "c.html", "d.html")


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


def _page_limit_warning(max_pages: int) -> dict[str, object]:
    return {"code": "page_limit_reached", "max_pages": max_pages}


def _crawl_five_pages_then_lower_max_pages(
    crawler_api: CrawlerApi,
    opensearch: OpenSearchProbe,
    web_site: WebSite,
    *,
    lowered_max_pages: int,
) -> None:
    """5 ページのサイトを打ち切らずに 1 回クロールして全文書を期限切れにし、`max_pages` を下げる。"""
    start_name, *linked_names = FIVE_PAGES
    start_urls = [web_site.url(start_name)]
    web_site.define(start_name, html_page(*linked_names))
    for name in linked_names:
        web_site.define(name, html_page(text=name))
    register_web_source(crawler_api, web_site.source_id, start_urls, max_pages=len(FIVE_PAGES))

    job = run_crawl(crawler_api, opensearch, web_site.source_id)

    # ページ数がちょうど `max_pages` なら、上限に達したとは記録しない(6.8.3)。
    assert not job.get("warnings"), f"no warning is expected: {job.get('warnings')}"
    assert expire_documents(opensearch, web_site.source_id) == len(FIVE_PAGES)
    update_web_source(crawler_api, web_site.source_id, start_urls, max_pages=lowered_max_pages)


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
    ("failure", "reason", "attempts"),
    [
        pytest.param(respond(503), "unreachable", MAX_ATTEMPTS, id="503-continues"),
        pytest.param(respond(403), "access_denied", 1, id="403-in-scope"),
        pytest.param(
            html_page(delay_secs=SLOW_RESPONSE_SECONDS),
            "unreachable",
            MAX_ATTEMPTS,
            id="timeout",
        ),
    ],
)
def test_a_persistently_failing_page_is_skipped_and_the_crawl_continues(
    crawler_api: CrawlerApi,
    opensearch: OpenSearchProbe,
    web_site: WebSite,
    source_id: str,
    failure: Response,
    reason: str,
    attempts: int,
) -> None:
    """【何を確認するか】(ケース 6)
    起点以外のページが 503 を返し続ける・403・タイムアウトのとき、そのページを飛ばして後のページを
    取り込み、ジョブが `succeeded` になって、警告に件数・分類・対象が残ること。

    【期待する結果とその根拠】
    503 とタイムアウトは 3 回まで試してから、403 は再試行せずに飛ばす(7.5・8.2)。
    """
    web_site.define("index.html", html_page("broken.html", "after.html"))
    web_site.define("broken.html", failure)
    web_site.define("after.html", html_page(text="page after the broken one"))
    register_web_source(crawler_api, source_id, [web_site.url("index.html")])

    job = run_crawl(crawler_api, opensearch, source_id)

    assert len(web_site.requests_to("broken.html")) == attempts
    assert job["warnings"] == [enumeration_skip_warning(reason, [web_site.url("broken.html")])], (
        job["warnings"]
    )
    assert set(indexed_documents(opensearch, source_id)) == {
        web_site.url("index.html"),
        web_site.url("after.html"),
    }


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


@pytest.mark.parametrize("kind", ["out_of_scope", "loop"])
def test_a_redirect_out_of_scope_or_in_a_loop_is_skipped_and_the_crawl_continues(
    crawler_api: CrawlerApi,
    opensearch: OpenSearchProbe,
    web_site: WebSite,
    source_id: str,
    kind: str,
) -> None:
    """【何を確認するか】(ケース 9)
    起点以外のページが範囲外へ転送される(SSO の障害を模す)・リダイレクトがループすると、そのページを
    飛ばして後のページを取り込み、ジョブが `succeeded` になること。範囲外の転送先には通信しないこと。

    【期待する結果とその根拠】
    判定できないので飛ばす(分類は `redirect_refused`。8.2)。範囲外の転送先には通信しない(7.6)。
    """
    web_site.define("index.html", html_page("moved.html", "after.html"))
    web_site.define("after.html", html_page(text="page after the moved one"))
    if kind == "out_of_scope":
        web_site.define("moved.html", redirect(web_site.url("login", host=OTHER_HOST)))
    else:
        web_site.define("moved.html", redirect("loop.html"))
        web_site.define("loop.html", redirect("moved.html"))
    register_web_source(crawler_api, source_id, [web_site.url("index.html")])

    job = run_crawl(crawler_api, opensearch, source_id)

    assert web_site.requests_to("moved.html"), "the positive control: the requests are recorded"
    assert not any(request["host"] == OTHER_HOST for request in web_site.requests())
    assert job["warnings"] == [
        enumeration_skip_warning("redirect_refused", [web_site.url("moved.html")])
    ], job["warnings"]
    assert set(indexed_documents(opensearch, source_id)) == {
        web_site.url("index.html"),
        web_site.url("after.html"),
    }


@pytest.mark.parametrize(
    ("broken_names", "deletion_status", "remaining_names"),
    [
        pytest.param(("b.html",), "deleted", ("index.html", "a.html"), id="within-ratio"),
        pytest.param(
            ("a.html", "b.html"),
            "skipped_by_ratio",
            ("index.html", "a.html", "b.html"),
            id="over-ratio",
        ),
    ],
)
def test_documents_of_skipped_pages_are_deleted_only_within_the_ratio_rule(
    crawler_api: CrawlerApi,
    opensearch: OpenSearchProbe,
    web_site: WebSite,
    source_id: str,
    broken_names: tuple[str, ...],
    deletion_status: str,
    remaining_names: tuple[str, ...],
) -> None:
    """【何を確認するか】(CIT-77)
    飛ばしたページの期限切れの文書は、削除の割合が閾値以下なら削除され、超えれば削除されないこと。

    【前提と手順】
    3 ページをクロールする → 全文書を期限切れにする → 1 ページまたは 2 ページを 403 にして再クロール
    する。

    【期待する結果とその根拠】
    飛ばしがあっても列挙は完了するので、削除の判断は通常どおり行う(13.4)。対象 1 件 / 3 件は閾値 0.5
    以下なので削除し、2 件 / 3 件は超えるので `skipped_by_ratio`。どちらもジョブは `succeeded`。
    """
    _crawl_three_pages(crawler_api, opensearch, web_site)
    for name in broken_names:
        web_site.define(name, respond(403))

    job = run_crawl(crawler_api, opensearch, source_id)

    assert job["warnings"] == [
        enumeration_skip_warning("access_denied", [web_site.url(name) for name in broken_names])
    ], job["warnings"]
    result = opensearch.fetch_deletion_result(job["job_id"])
    assert result is not None and result["status"] == deletion_status, result
    assert (result["target_count"], result["denominator"]) == (len(broken_names), 3), result
    assert set(indexed_documents(opensearch, source_id)) == {
        web_site.url(name) for name in remaining_names
    }


def test_consecutive_failures_fail_the_job_and_delete_nothing(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(CIT-78)
    起点以外のページが 20 件続けて失敗すると、ジョブが `failed` になって列挙をそこで打ち切り、期限切れの
    既存の文書が削除されないこと。それまでに飛ばした件数は警告に残ること。

    【前提と手順】
    3 ページをクロールする → 全文書を期限切れにする → 起点のリンクを `a.html` と 403 の 21 ページに
    して再クロールする(`b.html` はリンクされなくなり、列挙が完了すれば削除の対象になる)。

    【期待する結果とその根拠】
    サイト全体の障害とみなして打ち切る(architecture 6.3)。20 件目で止まり、21 件目は要求しない。
    """
    document_ids = _crawl_three_pages(crawler_api, opensearch, web_site)
    broken_names = [f"broken{number:02}.html" for number in range(CONSECUTIVE_SKIP_LIMIT + 1)]
    web_site.define("index.html", html_page("a.html", *broken_names))
    for name in broken_names:
        web_site.define(name, respond(403))

    job = run_crawl_that_fails(
        crawler_api,
        opensearch,
        source_id,
        "enumeration_incomplete:",
        f"列挙中のエラーが {CONSECUTIVE_SKIP_LIMIT} 件続いた",
    )

    skipped_names = broken_names[:CONSECUTIVE_SKIP_LIMIT]
    assert all(len(web_site.requests_to(name)) == 1 for name in skipped_names)
    assert web_site.requests_to(broken_names[CONSECUTIVE_SKIP_LIMIT]) == []
    assert job["warnings"] == [
        enumeration_skip_warning("access_denied", [web_site.url(name) for name in skipped_names])
    ], job["warnings"]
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


def test_reaching_max_pages_completes_the_job_with_a_warning(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 14a)
    `max_pages` に達するとジョブが `succeeded` になり、上限までに要求したページが検索でき、
    ジョブ記録の警告に上限が残ること。

    【期待する結果とその根拠】
    起点と `a.html` の 2 ページを要求して打ち切り、`b.html` は要求しない(6.1・6.5)。警告は
    `page_limit_reached` で、`max_pages` の値を持つ(6.8.4)。
    """
    web_site.define("index.html", html_page("a.html", "b.html", text="startmarkerlimit"))
    web_site.define("a.html", html_page(text="insidemarkerlimit"))
    web_site.define("b.html", html_page(text="outsidemarkerlimit"))
    register_web_source(crawler_api, source_id, [web_site.url("index.html")], max_pages=2)

    job = run_crawl(crawler_api, opensearch, source_id)

    assert job["warnings"] == [_page_limit_warning(2)], job["warnings"]
    assert job["registration"]["created_count"] == 2, job["registration"]
    requested_paths = [request["target"] for request in web_site.requests()]
    assert requested_paths == [web_site.path("index.html"), web_site.path("a.html")]
    for marker, name in (("startmarkerlimit", "index.html"), ("insidemarkerlimit", "a.html")):
        hits = opensearch.search_content(source_id, marker)
        assert [hit["_source"]["external_id"] for hit in hits] == [web_site.url(name)], marker
    assert opensearch.search_content(source_id, "outsidemarkerlimit") == []


def test_a_page_with_far_more_links_than_max_pages_does_not_fail_the_job(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 14b。Issue #126 の再現)
    起点のページが `max_pages` の 10 倍を超える範囲内のリンクを持っていても、ジョブが `failed` に
    ならず、上限まで取り込んで `succeeded` になること。

    【期待する結果とその根拠】
    見つけた URL の数は、上限・失敗の条件にしない(6.5。確定 CW-K-36)。`max_pages` 2 に対して
    リンク 50 件で、要求するのは起点と先頭のリンクの 2 ページ。
    """
    linked_names = [f"page{number}.html" for number in range(50)]
    web_site.define("index.html", html_page(*linked_names))
    web_site.define(linked_names[0], html_page(text="first linked page"))
    register_web_source(crawler_api, source_id, [web_site.url("index.html")], max_pages=2)

    job = run_crawl(crawler_api, opensearch, source_id)

    assert job["warnings"] == [_page_limit_warning(2)], job["warnings"]
    assert set(indexed_documents(opensearch, source_id)) == {
        web_site.url("index.html"),
        web_site.url(linked_names[0]),
    }


def test_documents_beyond_max_pages_are_deleted_after_the_ttl(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 14c)
    以前に登録した文書のうち、上限の外に出たものが、期限の後の打ち切るクロールで削除され、上限の
    内の文書は残ること。

    【前提と手順】
    5 ページを `max_pages` 5 でクロールする → 全文書を期限切れにする → `max_pages` を 3 にして
    再クロールする。5 ページはどれも 200 のまま。

    【期待する結果とその根拠】
    打ち切った回も通常の成功と同じように削除を行う(6.8.5。確定 CW-K-39)。対象 2 件 / 5 件は、
    割合ルールの閾値 0.5 以下なので削除される。
    """
    _crawl_five_pages_then_lower_max_pages(crawler_api, opensearch, web_site, lowered_max_pages=3)

    job = run_crawl(crawler_api, opensearch, source_id)

    assert job["warnings"] == [_page_limit_warning(3)], job["warnings"]
    result = opensearch.fetch_deletion_result(job["job_id"])
    assert result is not None and result["status"] == "deleted", result
    assert (result["target_count"], result["deleted_count"]) == (2, 2), result
    assert set(indexed_documents(opensearch, source_id)) == {
        web_site.url(name) for name in FIVE_PAGES[:3]
    }


def test_the_ratio_rule_stops_the_deletion_of_a_crawl_cut_at_max_pages(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 14d)
    打ち切ったクロールの削除の割合が閾値を超えるとき、安全装置が働いて何も削除されないこと。

    【前提と手順】
    ケース 14c と同じで、下げた後の `max_pages` だけを 2 にする。

    【期待する結果とその根拠】
    対象 3 件 / 5 件は閾値 0.5 を超え、最小件数 0 以下でもないので `skipped_by_ratio`。安全装置は
    打ち切った回もこれまでどおり働く(6.8.1。確定 CW-K-39)。ジョブは `succeeded` のまま。
    """
    _crawl_five_pages_then_lower_max_pages(crawler_api, opensearch, web_site, lowered_max_pages=2)
    document_ids = opensearch.source_document_ids(source_id)

    job = run_crawl(crawler_api, opensearch, source_id)

    assert job["warnings"] == [_page_limit_warning(2)], job["warnings"]
    result = opensearch.fetch_deletion_result(job["job_id"])
    assert result is not None and result["status"] == "skipped_by_ratio", result
    assert (result["target_count"], result["denominator"]) == (3, 5), result
    assert opensearch.source_document_ids(source_id) == document_ids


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
