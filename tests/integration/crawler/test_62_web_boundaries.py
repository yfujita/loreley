"""CIT-80〜CIT-83: Web Connector の範囲・秘密情報・接続先の拒否・取り消し(connector-web 13.4)。

目的:
    範囲外に通信しないこと、認証値が索引・ジョブ記録・ログに残らないこと、内部のサービスに接続しない
    こと、実行中のクロールを取り消せることを、実機の構成で確かめる。

参照する設計書の章:
    - connector-web-v0.4.md 4章(範囲と外向き通信の防御)、10章(秘密情報)、11章(取り消し)、
      13.4(結合テストのケース 8・11・16・17)

扱うシナリオ: CIT-80(範囲外)、CIT-81(認証値)、CIT-82(接続先の拒否)、CIT-83(取り消し)
"""

import json
import secrets
import time
from typing import Any

import pytest

from crawler_container import fetch_crawler_logs
from support import (
    JOBS_INDEX,
    CrawlerApi,
    OpenSearchProbe,
    expect_json,
    parse_instant,
    poll_until,
    run_crawl,
    utc_now,
    wait_for_job,
    wait_for_lock_released,
)
from web_support import (
    OTHER_HOST,
    SITE_HOST,
    WebSite,
    html_page,
    indexed_documents,
    register_web_source,
    respond,
    run_crawl_that_fails,
    start_crawl,
    text_page,
)

# 取り消しが反映されるまでの上限。1 要求の期限(10 秒)+ 待ちの刻み 1 秒(11.3)に、ジョブ記録の
# 書き込みなどの余裕を足した値。
CANCEL_TIMEOUT_SECONDS = 15.0
# 429 の応答で待たせる秒数。取り消しの上限より十分に長く、`Retry-After` の上限(既定 120 秒)以内。
RETRY_AFTER_SECONDS = 60
# 429 を受けた Crawler が、取得のリトライの待ち(既定 1 秒)を終えて、Connector のペーシングの待ちに
# 入るまでの秒数。
CRAWLER_RETRY_BACKOFF_SETTLE_SECONDS = 3.0


def test_links_out_of_scope_are_never_requested(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 8)
    範囲外のパスと別のホストへのリンクに、要求を送らないこと。

    【期待する結果とその根拠】
    起点が `…/<source_id>/index.html` なので、範囲は `…/<source_id>/` の下(4.1)。サーバが受けた
    要求は範囲内の 2 件だけ。範囲外のページも 200 を返すので、要求すれば記録と文書に現れる。
    """
    outside_path = f"/{source_id}-outside/page.html"
    web_site.define(
        "index.html",
        html_page(
            "inside.html",
            outside_path,
            f"../{source_id}-up.html",
            web_site.url("page.html", host=OTHER_HOST),
        ),
    )
    web_site.define("inside.html", html_page(text="inside"))
    web_site.define_key(outside_path, html_page(text="outside"))
    web_site.define_key(f"/{source_id}-up.html", html_page(text="up"))
    web_site.define("page.html", html_page(text="other host"))
    register_web_source(crawler_api, source_id, [web_site.url("index.html")])

    job = run_crawl(crawler_api, opensearch, source_id)

    assert job["registration"]["enumerated_count"] == 2, job["registration"]
    requested = [(request["host"], request["target"]) for request in web_site.requests()]
    assert requested == [
        (SITE_HOST, web_site.path("index.html")),
        (SITE_HOST, web_site.path("inside.html")),
    ]


def test_urls_with_credentials_are_not_requested_nor_recorded(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 11)
    認証値(`?token=`・`;password=`・`?X-Amz-Signature=`)を持つリンクが、要求されず、索引・
    ジョブ記録・Crawler のログに出ないこと。除外した件数がジョブ記録の `warnings` に残ること。

    【期待する結果とその根拠】
    認証値を含む URL は範囲外で、件数だけを `secret_urls_excluded` に記録する(10.1。確定
    CW-K-22)。値はテストごとに乱数にする(ほかの実行の記録と混同しない)。
    """
    values = [f"itsecret{secrets.token_hex(8)}" for _ in range(3)]
    web_site.define(
        "index.html",
        html_page(
            "inside.html",
            f"token.html?token={values[0]}",
            f"password.html;password={values[1]}",
            f"signed.html?X-Amz-Signature={values[2]}",
        ),
    )
    web_site.define("inside.html", html_page(text="inside"))
    for name in ("token.html", "password.html", "signed.html"):
        web_site.define(name, html_page(text=name))
    register_web_source(crawler_api, source_id, [web_site.url("index.html")])

    job = run_crawl(crawler_api, opensearch, source_id)

    assert job["warnings"] == [{"code": "secret_urls_excluded", "count": 3}], job["warnings"]
    assert set(indexed_documents(opensearch, source_id)) == {
        web_site.url("index.html"),
        web_site.url("inside.html"),
    }
    logs = fetch_crawler_logs()
    assert "認証値で範囲外=3" in logs, "the positive control: the crawl of this test is in the log"
    records = {
        "requests": json.dumps(web_site.requests()),
        "search index": json.dumps(opensearch.source_documents(source_id)),
        "job records": json.dumps(
            opensearch.search(JOBS_INDEX, {"term": {"source_id": source_id}})
        ),
        "crawler log": logs,
    }
    for value in values:
        for place, content in records.items():
            assert value not in content, f"a credential value leaked into the {place}"


@pytest.mark.parametrize(
    "start_url",
    ["http://opensearch:9200/", "http://indexer:8000/healthz"],
    ids=["opensearch", "indexer"],
)
def test_internal_services_of_the_compose_network_are_refused(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, source_id: str, start_url: str
) -> None:
    """【何を確認するか】(ケース 16)
    起点に同じ compose のネットワークのサービス(OpenSearch・Indexer)を登録してクロールすると、
    接続せずに `failed`(`source_access_denied`)になること。

    【期待する結果とその根拠】
    サービス名はプライベート IP に解決されるので、固定の拒否範囲では防げない。compose.yaml が
    ネットワークのサブネットを `LORELEY_CRAWLER_WEB_DENIED_NETWORKS` に渡して拒否する
    (4.3。確定 CW-K-17)。登録は名前解決をしないので通る。
    """
    register_web_source(crawler_api, source_id, [start_url])

    run_crawl_that_fails(
        crawler_api, opensearch, source_id, "source_access_denied:", "接続できないアドレス"
    )

    assert opensearch.count_source_documents(source_id) == 0


def _cancel_and_wait(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, job_id: str
) -> dict[str, Any]:
    """実行中のジョブを取り消し、上限の時間内に `cancelled` になることを確かめる。"""
    requested_at = utc_now()
    response = crawler_api.cancel_job(job_id)
    expect_json(response, 202)
    job = wait_for_job(opensearch, job_id)
    assert job["status"] == "cancelled", job
    cancel_secs = (parse_instant(job["finished_at"]) - requested_at).total_seconds()
    assert cancel_secs <= CANCEL_TIMEOUT_SECONDS, f"cancellation took {cancel_secs}s"
    wait_for_lock_released(opensearch, job["source_id"])
    return job


def test_a_crawl_of_slow_and_missing_pages_is_cancelled_during_the_enumeration(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 17 の列挙中)
    遅い 404 が続くサイトのクロール中に取り消すと、期限内に `cancelled` になり、残りのページを
    要求しないこと。

    【前提と手順】
    404 は文書にならないので、起点を返した後の列挙の `next()` は、残りのページ(30 件、1 件あたり 2 秒以上)を
    処理し終えるまで戻らない。

    【期待する結果とその根拠】
    `next()` が戻らない間は Crawler の確認点を通らないので、Connector が `interrupt` を要求の前と
    待ちの途中で確かめないと、期限内に止まらない(11.1・11.3。確定 CW-K-16)。
    """
    names = [f"missing{number}.html" for number in range(30)]
    web_site.define("index.html", html_page(*names))
    for name in names:
        web_site.define(name, respond(404, delay_secs=2.0))
    register_web_source(crawler_api, source_id, [web_site.url("index.html")])

    job_id = start_crawl(crawler_api, source_id)
    poll_until(
        web_site.requests,
        lambda found: len(found) >= 3,
        timeout_secs=30.0,
        poll_interval_secs=0.2,
        what="the enumeration requesting pages",
    )
    _cancel_and_wait(crawler_api, opensearch, job_id)

    assert len(web_site.requests()) < 1 + len(names)


def test_a_crawl_is_cancelled_during_the_fetch_stage_without_skip_records(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 17 の取得中)
    取得の段階で取り消すと、期限内に `cancelled` になり、スキップ記録が増えないこと。

    【前提と手順】
    HTML 以外は、列挙では本文を読まず、取得で要求し直す(6.6)。各テキストは、1 回目(列挙)は
    すぐ返し、2 回目以降(取得)は 429 と長い `Retry-After` を返す。Crawler が取得をリトライすると、
    Connector はペーシングで `Retry-After` の時間を待つ。この待ちの途中で取り消す。

    【期待する結果とその根拠】
    `fetch` の中の待ちの間は Crawler の確認点を通らないので、Connector が `interrupt` を確かめないと
    期限内に止まらない。中断は取得の失敗ではないので、リトライ・スキップ記録・連続スキップに
    数えない(11.3)。
    """
    names = [f"file{number}.txt" for number in range(3)]
    web_site.define("index.html", html_page(*names))
    limited = respond(429, headers={"Retry-After": str(RETRY_AFTER_SECONDS)})
    for name in names:
        web_site.define(name, text_page(name), limited)
    register_web_source(crawler_api, source_id, [web_site.url("index.html")])
    # 起点と各テキストの列挙と、最初の取得。
    requests_until_limited = 1 + len(names) + 1

    job_id = start_crawl(crawler_api, source_id)
    poll_until(
        web_site.requests,
        lambda found: len(found) >= requests_until_limited,
        timeout_secs=30.0,
        poll_interval_secs=0.2,
        what="the fetch stage requesting a text file again",
    )
    time.sleep(CRAWLER_RETRY_BACKOFF_SETTLE_SECONDS)
    job = _cancel_and_wait(crawler_api, opensearch, job_id)

    assert len(web_site.requests()) == requests_until_limited, "the retry must still be waiting"
    skip_query = {
        "bool": {"filter": [{"term": {"record_type": "skip"}}, {"term": {"source_id": source_id}}]}
    }
    assert opensearch.count(JOBS_INDEX, skip_query) == 0
    assert job["registration"]["skipped_count"] == 0, job["registration"]
