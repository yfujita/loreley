"""CIT-60〜CIT-66: Web Connector の主要フローと、文書の同一性・内容(connector-web 13.4)。

目的:
    実 Indexer・実 OpenSearch と、テスト用の HTTP サーバ(`web-site/server.py`)で、Web のソースの
    登録から検索までが通り、再クロールで文書が更新・変更なし・削除になることを確かめる。

参照する設計書の章:
    - connector-web-v0.4.md 5章(URL の正規化と同一性)、6章(列挙)、9章(メタデータと原本)、
      13.4(結合テストのケース 1〜4・12・13・15)
    - connector-web-v0.9.md 9.4(Office 文書と CSV・TSV の `Content-Type`、拡張子による補正)
    - indexer-api-v0.11.md 4.3(変更なしの判定。`source_updated_at` は任意)

扱うシナリオ: CIT-60(登録と検索)、CIT-61(変更なし・`Last-Modified` なし)、CIT-62(更新と削除)、
CIT-63(セッション ID)、CIT-64(URL の表記違い)、CIT-65(文字コード)、CIT-66(Office 文書と CSV・TSV)
"""

from support import (
    SAMPLES_DIR,
    CrawlerApi,
    OpenSearchProbe,
    compute_document_id,
    parse_instant,
    run_crawl,
)
from web_support import (
    LAST_MODIFIED,
    SITE_HOST,
    WebSite,
    expire_documents,
    html_page,
    indexed_documents,
    redirect,
    register_web_source,
    respond,
    search_phrase,
    text_page,
)

LAST_MODIFIED_INSTANT = parse_instant("2026-01-05T03:04:05+00:00")

_OOXML = "application/vnd.openxmlformats-officedocument."
# (サンプル, 正式な MIME タイプ, 本文にだけある日本語)
OFFICE_AND_DELIMITED_CASES = (
    ("sample.docx", f"{_OOXML}wordprocessingml.document", "出張旅費の精算"),
    ("sample.xlsx", f"{_OOXML}spreadsheetml.sheet", "在宅勤務の申請"),
    ("sample.pptx", f"{_OOXML}presentationml.presentation", "情報セキュリティの基本"),
    ("sample.csv", "text/csv", "第一会議室の棚"),
    ("sample.tsv", "text/tab-separated-values", "内線番号は総務部"),
)


def test_web_documents_of_each_type_are_indexed_and_searchable(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 1)
    Web のソースを登録してクロールすると、起点から辿った HTML・テキスト・Markdown・PDF が索引され、
    検索できること。

    【前提と手順】
    起点の HTML が、下の階層の HTML・テキスト・Markdown・PDF にリンクする。登録してクロールする。

    【期待する結果とその根拠】
    `succeeded` で 5 件が作られる。`external_id` と `url` は正規化した URL(5章・9.3)、`path` はなし、
    `source_updated_at` は `Last-Modified`(9.2)、HTML の `title` は `<title>`、HTML 以外は URL の
    最後のセグメント(9.3)。

    【fake では確認できず実機で確認する点】
    Crawler のコンテナから別ネットワークのサーバへの HTTP 通信と、実 Indexer の抽出(PDF を含む)。
    """
    web_site.define(
        "index.html",
        html_page(
            "sub/page.html",
            "note.txt",
            "readme.md",
            "manual.pdf",
            text="webindexmarker",
            title="Web Top",
        ),
    )
    web_site.define("sub/page.html", html_page(text="websubmarker", title="Sub Page"))
    web_site.define("note.txt", text_page("webtextmarker"))
    web_site.define(
        "readme.md",
        respond(
            body=b"# readme\n\nwebmarkdownmarker\n",
            content_type="text/markdown; charset=utf-8",
            last_modified=LAST_MODIFIED,
        ),
    )
    web_site.define(
        "manual.pdf",
        respond(
            body=(SAMPLES_DIR / "sample.pdf").read_bytes(),
            content_type="application/pdf",
            last_modified=LAST_MODIFIED,
        ),
    )
    register_web_source(crawler_api, source_id, [web_site.url("index.html")])

    job = run_crawl(crawler_api, opensearch, source_id)

    assert job["registration"]["enumerated_count"] == 5, job["registration"]
    assert job["registration"]["created_count"] == 5, job["registration"]
    assert not job.get("warnings"), f"no warning is expected: {job.get('warnings')}"
    expected = {
        "index.html": ("text/html", "Web Top", "webindexmarker"),
        "sub/page.html": ("text/html", "Sub Page", "websubmarker"),
        "note.txt": ("text/plain", "note.txt", "webtextmarker"),
        "readme.md": ("text/markdown", "readme.md", "webmarkdownmarker"),
        "manual.pdf": ("application/pdf", "manual.pdf", "pdfmarkerdelta"),
    }
    documents = indexed_documents(opensearch, source_id)
    assert set(documents) == {web_site.url(name) for name in expected}
    for name, (mime_type, title, marker) in expected.items():
        url = web_site.url(name)
        document = documents[url]
        assert (document["mime_type"], document["title"]) == (mime_type, title), document
        assert document["url"] == url, document
        assert "path" not in document, document
        assert parse_instant(document["source_updated_at"]) == LAST_MODIFIED_INSTANT, document
        hits = opensearch.search_content(source_id, marker)
        assert [hit["_id"] for hit in hits] == [compute_document_id(source_id, url)], marker


def test_web_office_and_delimited_documents_are_indexed_by_content_type_or_extension(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(CIT-66)
    docx・xlsx・pptx・CSV・TSV が、正式な `Content-Type` でも、`application/octet-stream` と URL の
    拡張子でも索引され、日本語で検索できること。CP932 の CSV が文字化けせずに本文になること。

    【前提と手順】
    起点の HTML が、5 形式を正式な `Content-Type` で返す URL(`official/`)、同じ原本を
    `application/octet-stream` で返す URL(`generic/`)、CP932 の CSV(`charset` の宣言なし)に
    リンクする。登録してクロールする。

    【期待する結果とその根拠】
    `succeeded` で 12 件(起点を含む)が作られ、警告はない。`mime_type` はどちらの URL でも正式な値
    (connector-web 9.4)、`title` は URL の最後のセグメント、`index_status=indexed`。日本語の連なりは、
    `official/` と `generic/` の 2 件に命中する。CP932 の CSV は UTF-8 に変換され(9.5)、タブ区切りの
    本文になる。

    【fake では確認できず実機で確認する点】
    バイナリの原本が、Crawler の取得からバッチ登録までで壊れずに、実 Indexer で抽出できること。
    """
    pages: list[str] = []
    for file_name, mime_type, _ in OFFICE_AND_DELIMITED_CASES:
        body = (SAMPLES_DIR / file_name).read_bytes()
        for directory, content_type in (
            ("official", mime_type),
            ("generic", "application/octet-stream"),
        ):
            name = f"{directory}/{file_name}"
            web_site.define(name, respond(body=body, content_type=content_type))
            pages.append(name)
    cp932_csv = "品名,取引先\r\n複合機の保守,㈱山田商事\r\n".encode("cp932")
    web_site.define("cp932.csv", respond(body=cp932_csv, content_type="text/csv"))
    web_site.define("index.html", html_page(*pages, "cp932.csv"))
    register_web_source(crawler_api, source_id, [web_site.url("index.html")])

    job = run_crawl(crawler_api, opensearch, source_id)

    assert job["registration"]["created_count"] == 12, job["registration"]
    assert not job.get("warnings"), f"no warning is expected: {job.get('warnings')}"
    documents = indexed_documents(opensearch, source_id)
    for file_name, mime_type, phrase in OFFICE_AND_DELIMITED_CASES:
        urls = [web_site.url(f"{directory}/{file_name}") for directory in ("generic", "official")]
        for url in urls:
            document = documents[url]
            assert (document["mime_type"], document["title"], document["index_status"]) == (
                mime_type,
                file_name,
                "indexed",
            ), document
        assert search_phrase(opensearch, source_id, phrase) == urls, phrase
    converted = documents[web_site.url("cp932.csv")]
    assert converted["content"] == "品名\t取引先\n複合機の保守\t㈱山田商事", converted


def test_recrawl_without_changes_is_unchanged_with_and_without_last_modified(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 2・3)
    内容を変えずに再クロールすると、文書が重複せず、すべて変更なしになること。`Last-Modified` のない
    ページは、`source_updated_at` を持たないまま変更なしになること。

    【前提と手順】
    `Last-Modified` のある HTML と、ない HTML・テキストを置き、2 回クロールする。

    【期待する結果とその根拠】
    2 回目は `unchanged_count=3`、`created_count=0`、`updated_count=0`(5章: `external_id` が安定)。
    `Last-Modified` のないページの索引の文書には、`source_updated_at` の項目がない(9.2)。取得時刻を
    入れると毎回 `updated` になるので、変更なしになることが、入れていない証拠になる。
    Search API が欠落を null で返すことは、api の結合テスト(`test_80_search.py`)が確かめる。
    """
    web_site.define("index.html", html_page("undated.html", "undated.txt"))
    web_site.define("undated.html", html_page(text="undatedhtml", last_modified=None))
    web_site.define("undated.txt", text_page("undatedtext", last_modified=None))
    register_web_source(crawler_api, source_id, [web_site.url("index.html")])

    first = run_crawl(crawler_api, opensearch, source_id)
    first_ids = opensearch.source_document_ids(source_id)
    second = run_crawl(crawler_api, opensearch, source_id)

    assert first["registration"]["created_count"] == 3, first["registration"]
    registration = second["registration"]
    assert (
        registration["unchanged_count"],
        registration["created_count"],
        registration["updated_count"],
    ) == (3, 0, 0), registration
    assert opensearch.source_document_ids(source_id) == first_ids
    documents = indexed_documents(opensearch, source_id)
    assert "source_updated_at" in documents[web_site.url("index.html")]
    for name in ("undated.html", "undated.txt"):
        assert "source_updated_at" not in documents[web_site.url(name)], name


def test_updated_pages_are_updated_and_disappeared_pages_are_deleted_after_the_ttl(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 4)
    ページを更新すると `updated` になり、消えたページ(404)と、リンクされなくなったページは、
    次のクロールで列挙されず、期限が過ぎていれば削除されること。

    【前提と手順】
    起点と 4 ページをクロールする → `kept.html` を書き換え、`removed.html` を 404 にし、起点から
    `unlinked.html` へのリンクを消す → 全文書を期限切れにして(`force_last_seen_at`。実時間で TTL を
    待たない)再クロールする。

    【期待する結果とその根拠】
    起点と `kept.html` が `updated`。`removed.html`・`unlinked.html` が削除される(対象 2 件 / 5 件で、
    割合ルールの閾値 0.5 以下)。`unlinked.html` は 200 のままだが、要求されない(範囲の定義は
    「到達できる集合」。4.1)。
    """
    web_site.define(
        "index.html", html_page("kept.html", "same.html", "removed.html", "unlinked.html")
    )
    web_site.define("kept.html", html_page(text="oldmarkerweb"))
    for name in ("same.html", "removed.html", "unlinked.html"):
        web_site.define(name, html_page(text=name))
    register_web_source(crawler_api, source_id, [web_site.url("index.html")])
    run_crawl(crawler_api, opensearch, source_id)
    assert opensearch.count_source_documents(source_id) == 5

    updated_at = "Tue, 10 Mar 2026 00:00:00 GMT"
    web_site.define("index.html", html_page("kept.html", "same.html", "removed.html"))
    web_site.define("kept.html", html_page(text="newmarkerweb", last_modified=updated_at))
    web_site.define("removed.html", respond(404))
    assert expire_documents(opensearch, source_id) == 5
    requests_before = len(web_site.requests_to("unlinked.html"))
    job = run_crawl(crawler_api, opensearch, source_id)

    registration = job["registration"]
    assert (
        registration["updated_count"],
        registration["unchanged_count"],
        registration["created_count"],
    ) == (2, 1, 0), registration
    result = opensearch.fetch_deletion_result(job["job_id"])
    assert result is not None and result["status"] == "deleted", result
    assert (result["target_count"], result["deleted_count"]) == (2, 2), result
    documents = indexed_documents(opensearch, source_id)
    assert set(documents) == {
        web_site.url(name) for name in ("index.html", "kept.html", "same.html")
    }
    kept = documents[web_site.url("kept.html")]
    assert "newmarkerweb" in kept["content"], kept
    assert parse_instant(kept["source_updated_at"]) == parse_instant("2026-03-10T00:00:00+00:00")
    assert len(web_site.requests_to("unlinked.html")) == requests_before


def test_session_ids_in_every_link_are_removed_and_the_recrawl_does_not_duplicate(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 12)
    全リンクにセッション ID(`;jsessionid=…` と `?PHPSESSID=…`)が付き、要求のたびに値が変わる
    サイトで、内部のページがすべて列挙され、`external_id` にセッション ID が入らず、再クロールで
    重複しないこと。

    【期待する結果とその根拠】
    セッション ID は範囲外にせず、除いて正規化する(10.1。確定 CW-K-18)。サーバが受けた要求にも
    セッション ID はない。本文のバイト列はリンクの中の値が毎回変わるので、再クロールの判定
    (変更なしか更新か)は確かめない。
    """
    links = ("a.html;jsessionid=__SESSION__", "b.html?PHPSESSID=__SESSION__")
    web_site.define("index.html", html_page(*links, replace_session_id=True))
    web_site.define(
        "a.html", html_page("c.html;jsessionid=__SESSION__", links[1], replace_session_id=True)
    )
    web_site.define(
        "b.html", html_page("index.html;jsessionid=__SESSION__", replace_session_id=True)
    )
    web_site.define("c.html", html_page(links[0], replace_session_id=True))
    register_web_source(crawler_api, source_id, [web_site.url("index.html")])
    expected_urls = {web_site.url(name) for name in ("index.html", "a.html", "b.html", "c.html")}

    first = run_crawl(crawler_api, opensearch, source_id)
    second = run_crawl(crawler_api, opensearch, source_id)

    assert first["registration"]["created_count"] == 4, first["registration"]
    assert second["registration"]["created_count"] == 0, second["registration"]
    assert second["registration"]["enumerated_count"] == 4, second["registration"]
    documents = indexed_documents(opensearch, source_id)
    assert set(documents) == expected_urls
    assert {document["url"] for document in documents.values()} == expected_urls
    requested_paths = [request["target"] for request in web_site.requests()]
    assert requested_paths, "the positive control: the requests are recorded"
    for target in requested_paths:
        assert "jsessionid" not in target and "PHPSESSID" not in target, target


def test_url_variants_that_normalize_or_redirect_together_become_one_document(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 13。条件はユーザー承認で限定。CW-K-19)
    RFC 3986 の正規化で同じになる URL(`%7E` と `~`、ホストの大文字、既定のポート)と、リダイレクトで
    まとまる URL(`docs` → `docs/`)は 1 件になり、リダイレクトのない `other` と `other/` は別の
    文書になること。

    【期待する結果とその根拠】
    文書は `index.html`・`~user.html`・`host.html`・`docs/`・`other`・`other/` の 6 件(5.1)。
    まとまる URL への要求は 1 回だけ(6.1)。
    """
    web_site.define(
        "index.html",
        html_page(
            "%7Euser.html",
            "~user.html",
            f"http://{SITE_HOST.upper()}:80{web_site.path('host.html')}",
            "host.html",
            "docs",
            "docs/",
            "other",
            "other/",
        ),
    )
    web_site.define("~user.html", html_page(text="tilde"))
    web_site.define("host.html", html_page(text="host"))
    web_site.define("docs", redirect("docs/", 301))
    web_site.define("docs/", html_page(text="docs directory"))
    web_site.define("other", html_page(text="without slash"))
    web_site.define("other/", html_page(text="with slash"))
    register_web_source(crawler_api, source_id, [web_site.url("index.html")])

    job = run_crawl(crawler_api, opensearch, source_id)

    names = ("index.html", "~user.html", "host.html", "docs/", "other", "other/")
    assert job["registration"]["enumerated_count"] == len(names), job["registration"]
    assert set(indexed_documents(opensearch, source_id)) == {web_site.url(name) for name in names}
    requested_paths = sorted(request["target"] for request in web_site.requests())
    assert requested_paths == sorted(web_site.path(name) for name in (*names, "docs"))


def test_japanese_encodings_are_converted_and_an_undeclared_euc_jp_page_fails_to_extract(
    crawler_api: CrawlerApi, opensearch: OpenSearchProbe, web_site: WebSite, source_id: str
) -> None:
    """【何を確認するか】(ケース 15)
    Shift_JIS の HTML(`<meta>` の宣言だけ / HTTP の `charset` だけ)が正しい本文で検索でき、宣言の
    ない EUC-JP(漢字を含む)は `extract_failed` になること。

    【期待する結果とその根拠】
    宣言に従い CP932 として UTF-8 に変換する(9.5)。`<meta charset="shift_jis">` は本文に残るが、
    Indexer は復号済みの文字列を解析するので本文は壊れない(欠点 4)。宣言のない EUC-JP は
    UTF-8 でも CP932 でも復号できず、受信したバイト列のまま送るので、Indexer が `extract_failed` に
    する(欠点 3)。抽出の失敗はジョブの結果を変えない。
    """
    meta_html = (
        '<html><head><meta charset="shift_jis"><title>社内規程</title></head>'
        "<body><p>出張旅費の精算は翌月末までに申請する。</p></body></html>"
    )
    header_html = (
        "<html><head><title>㈱の手引き</title></head>"
        "<body><p>①ﾃﾚﾜｰｸの勤務時間は各自で記録する。</p></body></html>"
    )
    euc_jp_html = (
        "<html><head><title>設備予約</title></head>"
        "<body><p>会議室の予約手順を説明します。申請書は総務部へ提出してください。</p></body></html>"
    )
    web_site.define("index.html", html_page("meta.html", "header.html", "euc.html"))
    web_site.define("meta.html", respond(body=meta_html.encode("cp932"), content_type="text/html"))
    web_site.define(
        "header.html",
        respond(body=header_html.encode("cp932"), content_type="text/html; charset=Shift_JIS"),
    )
    web_site.define(
        "euc.html", respond(body=euc_jp_html.encode("euc_jp"), content_type="text/html")
    )
    register_web_source(crawler_api, source_id, [web_site.url("index.html")])

    job = run_crawl(crawler_api, opensearch, source_id)

    assert job["registration"]["created_count"] == 4, job["registration"]
    documents = indexed_documents(opensearch, source_id)
    converted = {
        "meta.html": ("社内規程", "出張旅費の精算は翌月末までに申請する"),
        "header.html": ("㈱の手引き", "①ﾃﾚﾜｰｸの勤務時間は各自で記録する"),
    }
    for name, (title, sentence) in converted.items():
        document = documents[web_site.url(name)]
        assert document["index_status"] == "indexed", document
        assert document["title"] == title, document
        assert sentence in document["content"], document
    # 語の検索(索引の正規化と解析器の影響を受けないよう、記号と半角カナを含まない部分を使う)。
    assert search_phrase(opensearch, source_id, "出張旅費の精算") == [web_site.url("meta.html")]
    assert search_phrase(opensearch, source_id, "の勤務時間は") == [web_site.url("header.html")]
    failed = documents[web_site.url("euc.html")]
    assert failed["index_status"] == "extract_failed", failed
    assert "content" not in failed, failed
