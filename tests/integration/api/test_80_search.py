"""SIT-80〜SIT-96: Search API(SEP-01〜03)を実 OpenSearch・実 api に対して確かめる結合テスト。

目的:
    Search API の単体テストは OpenSearch を偽物にしている。この結合テストは、単体テストでは確認できない
    次の点を、実 OpenSearch・実 api(compose の `loreley-it` スタック)で確かめる(search-api-architecture
    13.3・13.5〜13.7)。期待値は検索結果から導かず、文書を作ったテストの側(または OpenSearch の直読み)で
    独立に決める。
      - クエリの意味: AND・`cross_fields`・フレーズ加点(`東京都`・`京都`、`経理 手順`)、キーワードなしの
        並び、`source_ids`、`total` が 10,000 超でも正確なこと、`offset + limit` の 10,000 / 10,001
      - ハイライト: `digest` が強調の印・要求の目印のないプレーンな文字列、`extract_failed` は `[]`、
        キーワードなしで本文の先頭、句読点・語区切りのない長い連続でも各断片が 300 コードポイント以下で
        当たりの語を含み、応答が壊れないこと
      - 取得(SEP-02)の切り出し(コードポイント単位)・範囲外・`extract_failed`・404・400
      - SEP-03 を OpenSearch の直読みと Admin の EP-01 に突き合わせる
      - 実パイプライン(Crawler → Indexer)で 1 件登録した文書を検索・取得でき、NFD のファイル名が
        NFC の `title` で索引されること
      - 設計が値を定めていない箇所(SAA-U-6・7・8)の実機の挙動を `[observed]` で記録する

合成文書(`SyntheticDocumentWriter`):
    結合テスト用の compose は原本の上限が 64 KiB で、`extract_failed`・日付なし・句読点なしの長い連続・
    10,001 件などを実パイプラインでは作れない。そこで、検索インデックスのエイリアスへ、Indexer が書く
    形の文書を直接書く(テスト側の書き込み。アプリの書き込み経路ではない)。書くのは `loreley-it` の
    専用スタックだと確認できたときだけで(確認できなければ失敗する。skip しない)、`it-search-` で
    始まる一意な `source_id` の文書だけを、完全一致(`term`)で消す(support.py の冒頭、README)。
    5 MiB 級の文書はここでは扱わない(`LORELEY_IT_SEARCH_HEAVY` の別ファイル)。

参照する設計書の章:
    - search-api-v0.2.md 2.2〜2.7(用語・入力・エラー・null・数値)、3 章(SEP-01)、4 章(SEP-02)、5 章(SEP-03)
    - search-api-architecture-v0.2.md 4 章(クエリ)、5 章(ハイライト)、6 章(取得)、13.3・13.5〜13.7
    - 日本語の全文検索の差分: search-api-v0.3.md 3.2・3.3a、search-api-architecture-v0.3.md 4 章・5 章・13 章
      (日本語の確認ケースは test_81_search_japanese.py)

扱うシナリオ: SIT-80〜SIT-97(各テストの docstring)
"""

import re
import time
import unicodedata
from contextlib import ExitStack
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from support import (
    ADMIN_API_URL,
    READ_LAG_POLL_INTERVAL_SECONDS,
    READ_LAG_TIMEOUT_SECONDS,
    SAMPLES_DIR,
    SEARCH_API_PREFIX,
    SEARCH_INDEX,
    AdminApi,
    OpenSearchProbe,
    SearchApi,
    SourceDirectory,
    SyntheticDocument,
    SyntheticDocumentWriter,
    compute_document_id,
    expect_error,
    expect_json,
    format_instant,
    hit_ids,
    observed,
    parse_instant,
    poll_until,
    register_source,
    run_crawl,
    search_body,
    unique_id,
)

# SEP-02・SEP-03 の応答のキー(search-api 4.2・5.2。項目は省略せず `null`)。
CONTENT_KEYS = {
    "document_id",
    "source_id",
    "title",
    "url",
    "path",
    "index_status",
    "content",
    "offset",
    "length",
    "total_length",
    "next_offset",
    "truncated",
}
SOURCE_ITEM_KEYS = {
    "source_id",
    "connector_type",
    "description",
    "status",
    "document_count",
    "last_crawl",
    "last_completed_at",
}
LAST_CRAWL_KEYS = {"status", "started_at", "finished_at"}
COMPLETED_STATUSES = ("succeeded", "partially_succeeded")
INT64_MAX = 9_223_372_036_854_775_807
WINDOW_LIMIT = 10_000
# SEP-03 と Admin の EP-01 に共通の、値そのものを比べる項目(EP-01 の行は `description` を持たない)。
SEARCH_SCALAR_KEYS = ("source_id", "connector_type", "description", "status", "document_count")
ADMIN_SCALAR_KEYS = tuple(key for key in SEARCH_SCALAR_KEYS if key != "description")


# --- 共通の小さな部品 ---


# 要求の目印の形(U+E000 または U+E001 の直後に 16 桁の小文字 16 進。SC 5.2)。
REQUEST_MARK_PATTERN = re.compile(r"[\ue000\ue001][0-9a-f]{16}")


def head_of(content: str, fragment: str) -> bool:
    """`fragment` が本文の先頭から始まる(キーワードなしの `digest` は本文の先頭)。"""
    return content.startswith(fragment)


def make_document(
    external_id: str, title: str, content: str | None, **extra: Any
) -> SyntheticDocument:
    return SyntheticDocument(external_id=external_id, title=title, content=content, **extra)


# --- クエリの意味 ---


def test_keywords_are_anded_case_insensitive_and_never_treated_as_syntax(
    search_api: SearchApi, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-80)
    `q` の語がすべて(AND)含まれる文書だけが当たること、英字の大文字小文字を区別しないこと、`q` が構文を
    持たないプレーンテキストであること(`*`・`OR`・`field:value` が演算子にならない)、記号のみの `q` が
    全件にならないこと。英語の部分一致は、単語として一致する文書より下位になること。

    【前提と手順】
    前提: 専用の `source_id` に 4 件(`alpha beta` を両方含む 2 件・`alpha` だけ・`alphabet` を含む 1 件)。
    手順: `q=alpha beta`・`q=ALPHA`・`q=alpha`・`q=alpha*`・`q=alpha OR zzz`・`q=title:alpha`・`q=---`・`q=*` を送る。

    【期待する結果とその根拠】
    - `alpha beta` は両方を含む 2 件だけ(AND。SC 4.4)。`ALPHA` と `alpha` は同じ結果(`nfkc_cf`)。
    - `alpha` は `alphabet` の文書にも当たる(`q` 全体の 2-gram のフレーズ。S 3.3a の英語の部分一致)が、
      `alpha` の語を含む 3 件より下位(S 3.2 の 3 段)。
    - `alpha*`・`alpha OR zzz`・`title:alpha` は、記号が演算子にならない。`alpha*` は語の `alpha` を持つ 3 件
      (`*` はワイルドカードではないので `alphabet` に当たらず、`alpha*` の並びもない)。`alpha OR zzz` は
      `or`・`zzz` も必須なので 0 件、`title:alpha` は `title` も必須なので 0 件(SC 13.7)。
    - `---`・`*`・`!!!` は、その並びを含む文書がないので 200・0 件で、全件にならない(`*` はどちらの
      アナライザでも語にならず、`---`・`!!!` は 2-gram を持つ。S 3.5)。並びを含む文書に当たることは
      SIT-120(C15)で確かめる。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の kuromoji・2-gram のアナライザの語の切り方と、3 段のクエリの実際の当たり方。
    """
    with synthetic_documents.owned_source("and") as source_id:
        both_first, both_second, alpha_only, alphabet = synthetic_documents.write(
            source_id,
            [
                make_document("1.txt", "Alpha Beta notes", "alpha and beta are both here"),
                make_document("2.txt", "plain", "BETA comes after ALPHA in this body"),
                make_document("3.txt", "plain", "only alpha appears here"),
                make_document("4.txt", "plain", "the alphabet is a long word"),
            ],
        )

        def ids_of(q: str) -> set[str]:
            return set(hit_ids(search_body(search_api, q=q, source_ids=[source_id])))

        word_matches = {both_first, both_second, alpha_only}
        assert ids_of("alpha beta") == {both_first, both_second}, "AND: both words are required"
        assert ids_of("ALPHA") == ids_of("alpha") == word_matches | {alphabet}
        ranked = hit_ids(search_body(search_api, q="alpha", source_ids=[source_id]))
        assert ranked[-1] == alphabet, f"a partial match must rank below the word matches: {ranked}"
        assert ids_of("alpha*") == word_matches, "* must not act as a wildcard"
        assert ids_of("alpha OR zzz") == set(), "OR must not act as an operator"
        assert ids_of("title:alpha") == set(), "field:value must not select a field"
        for symbols_only in ("---", "*", "!!!"):
            empty = search_body(search_api, q=symbols_only, source_ids=[source_id])
            assert (empty["items"], empty["total"]) == ([], 0), (
                f"a symbols-only q must not return all documents: {empty}"
            )


def test_a_word_in_the_title_and_another_in_the_summary_still_match_as_one_query(
    search_api: SearchApi, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-81)
    `経理 手順` のように、語が別のフィールド(`経理` がタイトルだけ・`手順` が要約だけ)にあっても、
    すべての語を含む文書として当たること(`cross_fields` + AND。0004 B-6 の観察と同じ向き)。

    【前提と手順】
    前提: 専用の `source_id` に 3 件。X(タイトルが `経理規程`・要約が `手順の説明`)、Y(タイトルが `経理規程`・
    要約なし)、Z(タイトルが別・要約が `手順の説明`)。本文はどれも ASCII だけ(日本語の語を含まない)。
    手順: `q=経理 手順`・`q=経理`・`q=手順` を送る。

    【期待する結果とその根拠】
    - `経理 手順` は X だけ(`best_fields` の AND なら 0 件になるところ、`cross_fields` で 1 件。SC 4.3)。
    - `経理` は X と Y、`手順` は X と Z(単独の語の当たり)。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の `cross_fields` が、3 フィールドにまたがる語を実際に 1 つのグループとして扱うこと。
    """
    with synthetic_documents.owned_source("cross") as source_id:
        doc_x, doc_y, doc_z = synthetic_documents.write(
            source_id,
            [
                make_document("x.txt", "経理規程", "body text only", summary="手順の説明"),
                make_document("y.txt", "経理規程", "body text only"),
                make_document("z.txt", "別の文書", "body text only", summary="手順の説明"),
            ],
        )

        def ids_of(q: str) -> set[str]:
            return set(hit_ids(search_body(search_api, q=q, source_ids=[source_id])))

        assert ids_of("経理 手順") == {doc_x}, "the title word and the summary word must combine"
        assert ids_of("経理") == {doc_x, doc_y}
        assert ids_of("手順") == {doc_x, doc_z}


def test_a_phrase_ranks_above_scattered_words_and_another_word_is_not_a_hit(
    search_api: SearchApi, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-82)
    `東京都` が、単語の区切りが違う `京都` の文書には(`東` が別の位置にあっても)当たらないこと。`東京` と
    `都` が離れた文書にも当たるが、同じ語順で並ぶ `東京都` の文書がフレーズの加点で上位になること。

    【前提と手順】
    前提: 専用の `source_id` に 4 件。TOKYO(タイトル・本文に `東京都` が連続)、SCATTERED(`東京` と `都` が
    離れて現れる)、KYOTO_EAST(`京都` の文書で、本文の別の位置に `東` がある)、KYOTO_ONLY(`東` を
    含まない `京都` の文書)。
    手順: `q=東京都`・`q=京都` を送る。

    【期待する結果とその根拠】
    - `東京都` は TOKYO と SCATTERED の 2 件(kuromoji の語 `東京`・`都` の AND。2-gram も `東京`・`京都` の
      連続が必要。S 3.2)で、TOKYO が先・`score` が大きい(SC 4.4)。
    - `京都` は TOKYO・KYOTO_EAST・KYOTO_ONLY の 3 件(`東京都` の中にも 2-gram の `京都` が連続している)。
      SCATTERED は当たらない。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の kuromoji の区切りと、フレーズの句(`should`)の加点が、AND で当たった文書の並びを
    実際に変えること。
    """
    with synthetic_documents.owned_source("phrase") as source_id:
        tokyo, scattered, kyoto_east, kyoto_only = synthetic_documents.write(
            source_id,
            [
                make_document("tokyo.txt", "東京都の案内", "東京都には多くの施設がある"),
                make_document("scattered.txt", "東京の案内", "東京の施設は多い。都が運営している"),
                make_document(
                    "kyoto-east.txt", "京都の案内", "京都には寺が多い。東の方角に山がある"
                ),
                make_document("kyoto-only.txt", "京都の案内", "京都には寺が多い。山がある"),
            ],
        )

        tokyo_result = search_body(search_api, q="東京都", source_ids=[source_id])
        assert hit_ids(tokyo_result) == [tokyo, scattered], (
            f"only TOKYO and SCATTERED match, the phrase ranks TOKYO first: {tokyo_result['items']}"
        )
        scores = [item["score"] for item in tokyo_result["items"]]
        assert scores[0] > scores[1] > 0, f"the phrase must add to the score: {scores}"

        kyoto_result = search_body(search_api, q="京都", source_ids=[source_id])
        assert set(hit_ids(kyoto_result)) == {tokyo, kyoto_east, kyoto_only}


# --- キーワードなしの並び・絞り込み・件数 ---


def test_without_a_keyword_documents_are_ordered_by_update_time_then_document_id(
    search_api: SearchApi, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-83)
    キーワードなしの並びが、`source_updated_at` の降順で、同じ日時は `document_id` の昇順、日付のない文書は
    末尾(その中も `document_id` の昇順)になること。`score` は `null`。ページをまたいでも同じ並びで、
    重複・取りこぼしがないこと。

    【前提と手順】
    前提: 専用の `source_id` に 6 件。日付が新しい順に F・A、同じ日付の B・C、日付なし(項目を書かない)の D・E。
    手順: `source_ids` だけで全件・`limit=2` のページ(`offset=0,2,4`)を取る。期待する並びは、
    テストが日付と `document_id`(独立実装のハッシュ)から計算する。

    【期待する結果とその根拠】
    - 全件の並びが期待どおり。ページの連結も同じ。各項目の `score` は `null`、日付は書いたとおりの
      UTC ISO 8601 ミリ秒、日付なしは `null`(SC 4.8。S 3.3)。`total` は 6。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の `sort`(`source_updated_at` 降順 → `document_id` 昇順)が、同順位・欠落の
    ドキュメントを含めて実際にこの順になること(SC 4.2 の「この組み合わせは結合テストで確認する」)。
    """
    newest = datetime(2026, 12, 5, 10, 0, 0, tzinfo=UTC)
    middle = datetime(2026, 12, 1, 0, 0, 0, tzinfo=UTC)
    same = datetime(2026, 11, 1, 9, 30, 0, 123000, tzinfo=UTC)
    dated = {"f.txt": newest, "a.txt": middle, "b.txt": same, "c.txt": same}
    undated = ("d.txt", "e.txt")
    with synthetic_documents.owned_source("order") as source_id:
        documents = [
            make_document(name, f"title of {name}", f"body of {name}", source_updated_at=moment)
            for name, moment in dated.items()
        ] + [make_document(name, f"title of {name}", f"body of {name}") for name in undated]
        synthetic_documents.write(source_id, documents)

        def document_id_of(name: str) -> str:
            return compute_document_id(source_id, name)

        dated_order = sorted(
            dated, key=lambda name: (-dated[name].timestamp(), document_id_of(name))
        )
        expected = [document_id_of(name) for name in dated_order] + sorted(
            document_id_of(name) for name in undated
        )

        whole = search_body(search_api, source_ids=[source_id])
        assert hit_ids(whole) == expected, f"order mismatch: {hit_ids(whole)} != {expected}"
        assert whole["total"] == 6
        assert [item["score"] for item in whole["items"]] == [None] * 6
        by_id = {item["document_id"]: item for item in whole["items"]}
        for name, moment in dated.items():
            assert by_id[document_id_of(name)]["source_updated_at"] == format_instant(moment)
        for name in undated:
            assert by_id[document_id_of(name)]["source_updated_at"] is None

        paged: list[str] = []
        for offset in (0, 2, 4):
            page = search_body(search_api, source_ids=[source_id], limit=2, offset=offset)
            assert (page["limit"], page["offset"], page["total"]) == (2, offset, 6)
            paged += hit_ids(page)
        assert paged == expected, "paging must neither repeat nor skip documents"


def test_source_ids_filter_unions_the_sources_and_an_unknown_id_gives_zero_hits(
    search_api: SearchApi, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-84)
    `source_ids` が、指定したデータソースの文書だけに絞ること(複数は OR)、存在しない ID は 400 ではなく
    0 件の 200 であること、`offset` が `total` 以上でも 200 で `items=[]`・`total` は実際の件数であること。

    【前提と手順】
    前提: 専用の 2 つの `source_id`(P に 3 件、Q に 2 件)。同じ語 `sharedword` を全文書が含む。
    手順: `source_ids` を P・Q・P と Q(繰り返し)・存在しない ID・P と存在しない ID にして、キーワードあり・
    なしで呼ぶ。`offset=3`(P の件数と同じ)を呼ぶ。

    【期待する結果とその根拠】
    - P だけなら P の 3 件、Q だけなら 2 件、両方なら 5 件(`total` も同じ)。存在しない ID は `total=0`・
      `items=[]`。P と存在しない ID は P の 3 件。
    - `offset=3`(P の 3 件に対して)は `items=[]`・`total=3`(S 3.5)。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の `terms` フィルタ(`keyword` の `source_id`)が、実際にこの絞り込みになること。
    """
    with ExitStack() as stack:
        source_p = stack.enter_context(synthetic_documents.owned_source("filter-p"))
        source_q = stack.enter_context(synthetic_documents.owned_source("filter-q"))
        ids_p = synthetic_documents.write(
            source_p, [make_document(f"p{n}.txt", f"p{n}", "sharedword in P") for n in range(3)]
        )
        ids_q = synthetic_documents.write(
            source_q, [make_document(f"q{n}.txt", f"q{n}", "sharedword in Q") for n in range(2)]
        )
        unknown = unique_id("search-unknown")

        for keyword in (None, "sharedword"):
            only_p = search_body(search_api, q=keyword, source_ids=[source_p])
            assert (set(hit_ids(only_p)), only_p["total"]) == (set(ids_p), 3)
            only_q = search_body(search_api, q=keyword, source_ids=[source_q])
            assert (set(hit_ids(only_q)), only_q["total"]) == (set(ids_q), 2)
            both = search_body(search_api, q=keyword, source_ids=[source_p, source_q, source_p])
            assert (set(hit_ids(both)), both["total"]) == (set(ids_p) | set(ids_q), 5)
            nothing = search_body(search_api, q=keyword, source_ids=[unknown])
            assert (nothing["items"], nothing["total"]) == ([], 0), "an unknown id gives 0 hits"
            with_unknown = search_body(search_api, q=keyword, source_ids=[source_p, unknown])
            assert set(hit_ids(with_unknown)) == set(ids_p)

        beyond = search_body(search_api, source_ids=[source_p], offset=3)
        assert (beyond["items"], beyond["total"], beyond["offset"]) == ([], 3, 3)


def test_total_is_exact_above_10000_and_the_window_ends_at_10000(
    search_api: SearchApi, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-85)
    1 つのデータソースに 10,001 件ある状態で、`total` が 10,000 で切れずに正確(10,001)であること、
    `offset + limit` = 10,000 は 200 で、10,001 は OpenSearch に送られる前に 400 `invalid_request` に
    なること(取得できるのは先頭 10,000 件まで)。

    【前提と手順】
    前提: 専用の `source_id` に、小さな合成文書 10,001 件を Bulk(1,000 件ずつ)で書く(日付は 1 件ごとに
    1 秒ずつ進める。本文は全件が `bulkword` を含む)。
    手順: キーワードなし・`q=bulkword` で `limit=1` の `total` を読む。`offset=9900,limit=100`(合計 10,000)、
    `offset=9999,limit=1`(10,000)、`offset=9901,limit=100`(10,001)、`offset=10000,limit=1`(10,001)を呼ぶ。
    OpenSearch の `_count` も直接読む。

    【期待する結果とその根拠】
    - `total` は 10,001(キーワードあり・なしとも。`track_total_hits: true`。SC 4.9)。直読みの件数と一致。
    - 合計 10,000 までは 200 で、キーワードなしの並び(日付の降順)の末尾の位置の文書が、テストが計算した
      文書(新しい順に並べた 9,999 番目 = 日付が 2 番目に古い文書)になる。
    - 合計 10,001 は 400 `invalid_request`(`details.errors` が `offset`・`range` の 1 件。S 3.6)。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch が `track_total_hits: true` で 10,000 超を正確に数えること、`from + size` = 10,000 を
    受け付けること(`index.max_result_window` の既定。SC 4.9)。Bulk の投入・検索・削除の所要時間は
    `[observed]` に出す。
    """
    count = WINDOW_LIMIT + 1
    base = datetime(2026, 1, 1, tzinfo=UTC)
    with synthetic_documents.owned_source("window") as source_id:
        documents = [
            make_document(
                f"bulk-{number}.txt",
                f"bulk {number}",
                f"bulkword number {number}",
                source_updated_at=base + timedelta(seconds=number),
            )
            for number in range(count)
        ]
        started = time.monotonic()
        written = synthetic_documents.write(source_id, documents)
        bulk_seconds = time.monotonic() - started
        assert len(written) == count

        for keyword in (None, "bulkword"):
            first = search_body(search_api, q=keyword, source_ids=[source_id], limit=1)
            assert first["total"] == count, f"total must not stop at 10,000: {first['total']}"
        assert synthetic_documents.count(source_id) == count

        # 日付の降順。位置 p の文書は、日付が `count - 1 - p` 秒目のもの。
        def expected_at(position: int) -> str:
            return written[count - 1 - position]

        search_started = time.monotonic()
        last_window = search_body(search_api, source_ids=[source_id], limit=100, offset=9900)
        search_seconds = time.monotonic() - search_started
        assert len(last_window["items"]) == 100
        assert last_window["items"][0]["document_id"] == expected_at(9900)
        assert last_window["items"][-1]["document_id"] == expected_at(9999)
        edge = search_body(search_api, source_ids=[source_id], limit=1, offset=9999)
        assert hit_ids(edge) == [expected_at(9999)]
        edge_with_keyword = search_body(
            search_api, q="bulkword", source_ids=[source_id], limit=1, offset=9999
        )
        assert edge_with_keyword["total"] == count and len(edge_with_keyword["items"]) == 1

        for offset, limit in ((9901, 100), (10_000, 1), (9999, 2)):
            error = expect_error(
                search_api.search_documents(source_ids=[source_id], limit=limit, offset=offset),
                400,
                "invalid_request",
                expected_retryable=False,
            )
            assert error["details"]["errors"] == [{"field": "offset", "reason": "range"}], (
                f"offset={offset} limit={limit} must be rejected as an offset range: {error}"
            )

        delete_started = time.monotonic()
    delete_seconds = time.monotonic() - delete_started
    observed(
        "SIT-85 seconds",
        {
            "bulk_write_and_refresh_10001": round(bulk_seconds, 2),
            "search_limit100_offset9900": round(search_seconds, 3),
            "delete_and_verify_10001": round(delete_seconds, 2),
        },
    )


# --- ハイライト(`digest`) ---


def test_digest_is_a_plain_string_taken_from_the_body_and_empty_without_a_body(
    search_api: SearchApi, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-86)
    `digest` が強調の印のないプレーンな文字列(本文の断片そのもの。HTML のエスケープも加工もなし)で、
    要求の目印(U+E000・U+E001 + 16 桁の 16 進)を含まないこと(本文自体にある U+E000・U+E001 は残る)、
    当たりが本文になくタイトル・要約だけのときは本文の先頭になること、`extract_failed` は `[]`(`summary` も
    `null`)であること、キーワードなしでも本文の先頭が返ること。

    【前提と手順】
    前提: 専用の `source_id` に 6 件。MARKUP(本文に `<script>`・`<em>`・`&amp;` と `invoicekeyword`)、
    PLAIN(複数の文からなる本文。要約あり)、TITLE_ONLY(語はタイトルにだけあり、本文は別の話題)、
    BROKEN(`extract_failed`。タイトルだけ)、PUA(本文に U+E000・U+E001 の文字そのものと
    `puakeyword`)、EMOJI(語の前後に 4 バイトの絵文字と `emojikeyword`)。
    手順: `q=invoicekeyword`・`q=概要語`(PLAIN の要約だけにある語)・`q=壊れた`(BROKEN のタイトルにだけある語)・
    TITLE_ONLY を当てる語・`q=puakeyword`・`q=emojikeyword`・キーワードなしの一覧を取る。

    【期待する結果とその根拠】
    - MARKUP の `digest` は本文の断片で、`<script>`・`&amp;` が元のまま(`&lt;`・`&amp;amp;` にならない。
      SC 5.2 の `encoder` なし)。断片は `invoicekeyword` を含む。
    - 当たりが本文にない PLAIN(要約だけに当たる)・TITLE_ONLY は、本文の先頭(`content` がその断片で始まる)。
      PLAIN の `digest` に強調の印(`<em>` など)は付かない。
    - BROKEN は `digest=[]`・`summary=null`・`index_status=extract_failed`・`score` は数値(タイトルだけが対象)。
    - キーワードなしは、PLAIN・MARKUP・TITLE_ONLY で本文の先頭、BROKEN は `[]`(SC 5.3)。
    - どの `digest` にも、要求の目印の形(U+E000 または U+E001 の直後に 16 桁の 16 進)が現れない。
      PUA の `digest` は本文にある U+E000・U+E001 を残す(除くのは要求の目印だけ。SC 5.4)。
    - EMOJI の `digest` は絵文字を含み、各断片が本文の部分文字列で UTF-8 に変換できる(目印が
      サロゲートペアを割らない。SAA-U-13 (1))。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の unified ハイライタが、要求ごとの目印(`pre_tags`・`post_tags`)と `no_match_size` で
    実際にこの形の断片を返し、目印を除いた断片が元の本文の一部になること(`highlight` の欠落を `[]` にする
    アプリ側の処理を含む。SC 5。SAA-U-13 (4))。
    """
    # 断片は文の区切りで切られるので、マークアップと検索語を同じ文に置く。
    markup_content = (
        "前置き。<script>alert(1)</script> と <em>強調</em> と &amp; を含む invoicekeyword を記載。"
    )
    plain_content = "第一の文はここにあります。第二の文が続きます。第三の文で終わります。"
    title_only_content = "別の話題の本文です。語はここには出てきません。"
    pua_content = "前置き。本文に\ue000\ue001が含まれる puakeyword の文。"
    emoji_content = (
        "前置き。\N{GRINNING FACE}\N{GRINNING FACE} emojikeyword \N{GRINNING FACE}\U0002a6d6 の文。"
    )
    with synthetic_documents.owned_source("digest") as source_id:
        markup_id, plain_id, title_only_id, broken_id, pua_id, emoji_id = synthetic_documents.write(
            source_id,
            [
                make_document("markup.txt", "マークアップ", markup_content),
                make_document("plain.txt", "平文", plain_content, summary="概要語を含む要約"),
                make_document("title-only.txt", "titleonlyword の文書", title_only_content),
                make_document("broken.txt", "壊れた PDF", None),
                make_document("pua.txt", "pua document", pua_content),
                make_document("emoji.txt", "emoji document", emoji_content),
            ],
        )

        def item_of(q: str | None, document_id: str) -> dict[str, Any]:
            body = search_body(search_api, q=q, source_ids=[source_id])
            matches = [item for item in body["items"] if item["document_id"] == document_id]
            assert len(matches) == 1, f"{document_id} must be a hit of q={q!r}: {body['items']}"
            return dict(matches[0])

        markup = item_of("invoicekeyword", markup_id)
        assert markup["digest"], "a body match must give a digest"
        for fragment in markup["digest"]:
            assert fragment in markup_content, f"a fragment must be the original text: {fragment!r}"
        joined = "".join(markup["digest"])
        assert "invoicekeyword" in joined
        assert "<script>" in joined and "&amp;" in joined, f"must stay unescaped: {joined!r}"
        assert "&lt;" not in joined and "&amp;amp;" not in joined, (
            f"must not be encoded: {joined!r}"
        )

        summary_only = item_of("概要語", plain_id)
        assert summary_only["digest"] and head_of(plain_content, summary_only["digest"][0]), (
            f"no body match: the digest must be the head of the body: {summary_only['digest']}"
        )
        assert not any("<em>" in fragment for fragment in summary_only["digest"])
        title_only = item_of("titleonlyword", title_only_id)
        assert title_only["digest"] and head_of(title_only_content, title_only["digest"][0])

        broken = item_of("壊れた", broken_id)
        assert (broken["digest"], broken["summary"], broken["index_status"]) == (
            [],
            None,
            "extract_failed",
        )
        assert isinstance(broken["score"], float | int) and broken["score"] > 0, "scored by title"

        for document_id, content in ((plain_id, plain_content), (markup_id, markup_content)):
            headed = item_of(None, document_id)
            assert headed["score"] is None
            assert headed["digest"] and head_of(content, headed["digest"][0]), (
                f"without a keyword the digest is the head of the body: {headed['digest']}"
            )
        title_only_headed = item_of(None, title_only_id)
        assert title_only_headed["digest"] and head_of(
            title_only_content, title_only_headed["digest"][0]
        )
        assert item_of(None, broken_id)["digest"] == []

        # 本文自体の U+E000・U+E001 は残る。除かれるのは、要求の目印(乱数つき)だけ。
        pua = item_of("puakeyword", pua_id)
        pua_joined = "".join(pua["digest"])
        assert "puakeyword" in pua_joined and "\ue000\ue001" in pua_joined, (
            f"U+E000 and U+E001 in the body must stay: {pua['digest']!r}"
        )
        # 4 バイトの絵文字が割れない(割れると、応答の JSON への変換で失敗するか、本文と一致しない)。
        emoji = item_of("emojikeyword", emoji_id)
        assert emoji["digest"] and all(fragment in emoji_content for fragment in emoji["digest"])
        assert "emojikeyword" in "".join(emoji["digest"])
        for fragment in emoji["digest"]:
            fragment.encode("utf-8")

        # どの `digest` にも、要求の目印の形が残らない。
        for q in ("invoicekeyword", "概要語", "titleonlyword", "puakeyword", "emojikeyword", None):
            for item in search_body(search_api, q=q, source_ids=[source_id])["items"]:
                for fragment in item["digest"]:
                    assert not REQUEST_MARK_PATTERN.search(fragment), (
                        f"a mark of the request must not remain: {fragment!r}"
                    )


# `digest` の 1 断片の最大長(S 2.7。契約の上限)。結合テストはアプリのコードを import しない。
MAX_DIGEST_FRAGMENT_LENGTH = 300
UNBROKEN_RUN_LENGTH = 3000
HEAD_INDEX = 0
MIDDLE_INDEX = 1500
TAIL_INDEX = 2900
# 連続の中の先頭・中央・末尾に 1 か所ずつ置き、そのまま `q` にする目印。どれも 2 字以上(1 文字は
# 2-gram にならない)で、本文と同じ文字種の、連続の並びに現れない文字の組にする(本文のほかの位置に
# 当たると、`digest` がそちらを中心にする)。kuromoji が 1 文字ずつの語に分けうる種類は、位置ごとに
# 別の文字を使う。
LONG_RUN_MARKERS = {
    "kanji": ("\u9fa0\u9fa1", "\u9f9c\u9f9d", "\u9f98\u9f99"),
    "hiragana": ("ぁぁ", "んん", "ゔゔ"),
    "katakana": ("ァィ", "ゥヴ", "ォヮ"),
    "ascii": ("qqjj", "kkxx", "vvww"),
    "hex": ("0011", "aabb", "ccdd"),
    "digits": ("3333", "5555", "7777"),
    "fullwidth": ("ａａｂｂ", "ｃｃｄｄ", "ｅｅｆｆ"),  # noqa: RUF001
    "kanji_ext_b": (
        "\U0002a6d6\U0002a6d5",
        "\U0002a6d4\U0002a6d3",
        "\U0002a6d2\U0002a6d1",
    ),
}
# 本文にある U+E000・U+E001 そのもの(要求の目印ではないので `digest` に残る。SC 5.4)。
PUA_PAIR = "\ue000\ue001"
PUA_INDEX = 1400


def long_runs() -> dict[str, str]:
    """句読点・語区切りのない長い連続(3,000 コードポイント)。種類ごとに、決まった文字の並び。"""
    length = UNBROKEN_RUN_LENGTH
    hex_digits = "0123456789abcdef"
    fullwidth_alphanumerics = "".join(chr(0xFF41 + n) for n in range(26)) + "".join(
        chr(0xFF10 + n) for n in range(10)
    )
    return {
        "kanji": "".join(chr(0x4E00 + (n * 37) % 4000) for n in range(length)),
        "hiragana": "".join(chr(0x3042 + (n * 7) % 80) for n in range(length)),
        "katakana": "".join(chr(0x30A2 + (n * 5) % 80) for n in range(length)),
        "ascii": "".join(chr(ord("a") + (n * 7) % 26) for n in range(length)),
        "hex": "".join(hex_digits[(n * 7 + n // 16) % 16] for n in range(length)),
        "digits": "".join(str((n * n + n // 7) % 10) for n in range(length)),
        "fullwidth": "".join(
            fullwidth_alphanumerics[(n * 7) % len(fullwidth_alphanumerics)] for n in range(length)
        ),
        # 4 バイト文字(サロゲートペア)の漢字。コードポイントで数えて切ること。
        "kanji_ext_b": "".join(chr(0x20000 + (n * 37) % 4000) for n in range(length)),
    }


def with_planted(text: str, replacements: dict[int, str]) -> str:
    """`text` の指定した位置からを、置き換える文字列で上書きする(長さは変えない)。"""
    characters = list(text)
    for index, replacement in replacements.items():
        characters[index : index + len(replacement)] = replacement
    return "".join(characters)


def long_run_documents() -> dict[str, tuple[str, dict[str, str | None]]]:
    """種類ごとの本文と、検索の `q`(キーワードなし、先頭・中央・末尾の当たり)。

    `q` は、本文の先頭・中央・末尾に置いた目印(`LONG_RUN_MARKERS`)。どれも本文に 1 回だけ現れるので、
    当たりの位置が 1 か所に決まり、その周りが `digest` に入る。
    """
    documents: dict[str, tuple[str, dict[str, str | None]]] = {}
    for kind, run in long_runs().items():
        head, middle, tail = LONG_RUN_MARKERS[kind]
        text = with_planted(run, {HEAD_INDEX: head, MIDDLE_INDEX: middle, TAIL_INDEX: tail})
        if kind == "kanji":
            text = text[:PUA_INDEX] + PUA_PAIR + text[PUA_INDEX:]
        for marker in (head, middle, tail):
            assert text.count(marker) == 1, f"{kind}: {marker!r} must appear only once"
        documents[kind] = (
            text,
            {"no_keyword": None, "head": head, "middle": middle, "tail": tail},
        )
    return documents


def test_digest_with_a_long_unbroken_run_is_cut_to_the_maximum_around_the_hit(
    search_api: SearchApi, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-87。search-api-architecture 13.6 の 2 行目)
    句読点・語区切りのない長い連続(漢字・ひらがな・カタカナ・空白なしの ASCII・16 進・数字・全角英数・
    4 バイトの漢字。各 3,000 コードポイント)の `digest` の断片が、最大長(300 コードポイント。S 2.7 の
    契約の上限)以下に切られ、当たりの語が断片に入ること。応答が壊れない(JSON として読め、断片は本文の
    連続した部分文字列)こと。

    【前提と手順】
    前提: 専用の `source_id` に、種類ごとの連続を本文にした文書(小さな文書)。先頭・中央・末尾に、本文の
    ほかの位置に現れない目印(2〜4 字)を置く。漢字の本文の中央付近には、U+E000・U+E001 の文字そのものを
    置く。
    手順: 種類ごとに、キーワードなしと、先頭・中央・末尾の目印を `q` にして検索する(`long_run_documents`)。

    【期待する結果とその根拠】
    - どの検索も 200 で、対象の文書が当たり、`digest` の各断片が本文の連続した部分文字列で、300 コード
      ポイント以下(API が切る。SC 5.4)。
    - キーワードありは、`q` が断片に含まれる(当たり位置を保つ。窓の中心が最初の当たり)。
    - キーワードなしは、本文の先頭の 300 コードポイント(目印がないので先頭から。SC 5.3・5.4)。
    - 漢字の中央の当たりの断片に、本文にある U+E000・U+E001 が残る(要求の目印ではないので除かれず、
      窓もずれない)。
    - 断片は UTF-8 に変換できる(4 バイトの漢字の途中で割れない)。応答はそれが JSON として読めたことで確かめる。
    - 断片の長さは `[observed]` に記録する(合否の基準ではない)。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の unified ハイライタが、本番の形の目印(U+E000・U+E001 + 16 桁の 16 進)を、区切りの
    ない連続の中の当たりの語の位置に付けること(目印を除いた断片が、空のタグのときと同じ。SAA-U-13 (4))、
    4 バイト文字の途中に目印を入れないこと(同 (1))。
    """
    documents = long_run_documents()
    with synthetic_documents.owned_source("longrun") as source_id:
        ids = dict(
            zip(
                documents,
                synthetic_documents.write(
                    source_id,
                    [
                        make_document(f"{kind}.txt", f"{kind} run", text)
                        for kind, (text, _) in documents.items()
                    ],
                ),
                strict=True,
            )
        )
        lengths: dict[str, dict[str, list[int]]] = {}
        for kind, (text, queries) in documents.items():
            lengths[kind] = {}
            for label, q in queries.items():
                response = search_api.search_documents(q=q, source_ids=[source_id])
                body = expect_json(response, 200)
                hits = [item for item in body["items"] if item["document_id"] == ids[kind]]
                assert len(hits) == 1, f"{kind} ({label}) must hit its document: {body['items']}"
                digest = hits[0]["digest"]
                where = f"{kind} ({label})"
                assert digest, f"{where}: the digest must not be empty"
                assert all(isinstance(fragment, str) and fragment for fragment in digest)
                assert all(fragment in text for fragment in digest), (
                    f"{where}: every fragment must be a part of the body"
                )
                assert all(len(fragment) <= MAX_DIGEST_FRAGMENT_LENGTH for fragment in digest), (
                    f"{where}: every fragment must be at most {MAX_DIGEST_FRAGMENT_LENGTH} "
                    f"code points: {[len(fragment) for fragment in digest]}"
                )
                for fragment in digest:
                    fragment.encode("utf-8")  # 孤立サロゲートがあれば失敗する
                if q is None:
                    # 断片が最大長に届かない種類もありうるので、先頭であること(接頭辞)を確かめる。
                    assert text.startswith(digest[0]), (
                        f"{where}: without a keyword the digest is the head of the body"
                    )
                else:
                    assert any(q in fragment for fragment in digest), (
                        f"{where}: the matched word must be in a fragment (the window keeps the "
                        f"hit): {[len(fragment) for fragment in digest]}"
                    )
                lengths[kind][label] = [len(fragment) for fragment in digest]
        # 本文にある U+E000・U+E001 は、要求の目印ではないので残る(窓がずれず、除かれない)。
        kanji_text, kanji_queries = documents["kanji"]
        middle_hit = search_body(search_api, q=kanji_queries["middle"], source_ids=[source_id])
        [kanji_item] = [item for item in middle_hit["items"] if item["document_id"] == ids["kanji"]]
        assert any(PUA_PAIR in fragment for fragment in kanji_item["digest"]), (
            "U+E000 and U+E001 in the body must stay in the digest"
        )
        assert kanji_text.count(PUA_PAIR) == 1
        observed("SIT-87 digest fragment lengths (code points)", lengths)


def test_source_includes_with_highlight_is_observed_directly_on_opensearch(
    opensearch: OpenSearchProbe, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-88。SAA-U-7。観察)
    `_source.includes`(絞り込みに必要な項目だけ)と `highlight` を併用したときの OpenSearch の動作を、
    アプリが使っている `_source.excludes` + `highlight` と並べて、`[observed]` に記録する。アプリは
    `excludes` を使い続ける(切り替えは設計書の判断)。

    【前提と手順】
    前提: 専用の `source_id` に 1 件(本文に `includesword`)。
    手順: OpenSearch を直接検索する(アプリのコードは import しない)。同じクエリ・同じハイライト設定で、
    `_source` を `{"excludes": ["content"]}` と `{"includes": [...]}` にして 2 回。

    【期待する結果とその根拠】
    - どちらも 200 でヒットが 1 件(これが assertion)。`includes` のとき、`_source` のキーと `highlight` の
      有無・断片が `excludes` と同じかを `[observed]` に出す。
    """
    highlight = {
        "type": "unified",
        "fields": {"content.kuromoji": {}},
        "fragment_size": 150,
        "number_of_fragments": 3,
        "no_match_size": 150,
        "pre_tags": [""],
        "post_tags": [""],
    }
    includes = [
        "source_id",
        "title",
        "summary",
        "url",
        "path",
        "index_status",
        "source_updated_at",
    ]
    with synthetic_documents.owned_source("includes") as source_id:
        synthetic_documents.write(
            source_id,
            [
                make_document(
                    "i.txt", "includes 確認", "前置きの文。includesword を含む本文。後置きの文。"
                )
            ],
        )
        results: dict[str, dict[str, Any]] = {}
        for label, source_filter in (
            ("excludes", {"excludes": ["content"]}),
            ("includes", {"includes": includes}),
        ):
            body = opensearch.search_with_body(
                SEARCH_INDEX,
                {
                    "query": {
                        "bool": {
                            "filter": [{"term": {"source_id": source_id}}],
                            "must": [{"match": {"content.kuromoji": "includesword"}}],
                        }
                    },
                    "_source": source_filter,
                    "highlight": highlight,
                },
            )
            hits = body["hits"]["hits"]
            assert len(hits) == 1, f"{label}: one hit expected: {body}"
            results[label] = {
                "source_keys": sorted(hits[0]["_source"]),
                "highlight": hits[0].get("highlight"),
            }
        observed("SIT-88 SAA-U-7 _source.excludes + highlight", results["excludes"])
        observed("SIT-88 SAA-U-7 _source.includes + highlight", results["includes"])
        observed(
            "SIT-88 SAA-U-7 same highlight with includes",
            results["includes"]["highlight"] == results["excludes"]["highlight"],
        )


# --- 取得(SEP-02) ---


def mixed_text(length: int) -> str:
    """ASCII・日本語・サロゲートペア(絵文字)・結合文字が混ざった、`length` コードポイントの本文。"""
    unit = "abc日本語😀éx"
    return (unit * (length // len(unit) + 1))[:length]


def assert_content_response(
    body: dict[str, Any], *, document_id: str, source_id: str, title: str
) -> None:
    assert set(body) == CONTENT_KEYS, f"the SEP-02 body must have 12 keys: {set(body)}"
    assert (body["document_id"], body["source_id"], body["title"]) == (
        document_id,
        source_id,
        title,
    )


def test_fetch_returns_the_whole_body_a_range_and_pages_in_code_points(
    search_api: SearchApi, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-89)
    取得(SEP-02)が、全文(既定の `max_length` = 10,000 以内)・範囲(`offset`・`max_length`)・続きの取得
    (`next_offset`)を、**コードポイント単位**で返すこと(絵文字・結合文字を含む本文)。上限の
    `max_length` = 100,000 と、その超過(400)。

    【前提と手順】
    前提: 専用の `source_id` に 2 件。MIXED(絵文字・結合文字を含む 2,500 コードポイントの本文。URL・パスあり)、
    LARGE(150,000 コードポイントの本文)。
    手順: MIXED を既定・`offset=10&max_length=25`・`max_length=700` で `next_offset` をたどって取得。LARGE を
    `max_length=100000` で、続きを `next_offset` から取得。`max_length=100001` を送る。

    【期待する結果とその根拠】
    - 既定: `content` が本文と一致、`length` = `total_length` = 2,500、`next_offset` は `null`、`offset` は 0、
      `truncated` は `false`、タイトル・URL・パス・`index_status` が書いたとおり(S 4.2)。
    - 範囲: `content` = 本文の `[10:35]`(Python の `str` のスライス = コードポイント)、`length` = 25、
      `next_offset` = 35。ページを連結すると元の本文になり、最後の `next_offset` は `null`。
    - LARGE: 先頭 100,000 コードポイントと `next_offset=100000`、続きは残り 50,000 で `next_offset=null`。
      `max_length=100001` は 400 `invalid_request`(`max_length`・`range`)。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の `mget` で読んだ本文(絵文字・結合文字を含む)を、api がコードポイントで切り出し、
    JSON として欠けずに返すこと。
    """
    mixed = mixed_text(2500)
    large = "あ" * 150_000
    with synthetic_documents.owned_source("fetch") as source_id:
        mixed_id, large_id = synthetic_documents.write(
            source_id,
            [
                make_document(
                    "mixed.txt",
                    "取得の確認",
                    mixed,
                    url="https://example.invalid/mixed",
                    path="docs/mixed.txt",
                ),
                make_document("large.txt", "大きな本文", large),
            ],
        )

        whole = expect_json(search_api.fetch_document(mixed_id), 200)
        assert_content_response(
            whole, document_id=mixed_id, source_id=source_id, title="取得の確認"
        )
        assert whole["content"] == mixed
        assert (whole["offset"], whole["length"], whole["total_length"]) == (0, 2500, 2500)
        assert (whole["next_offset"], whole["truncated"]) == (None, False)
        assert (whole["url"], whole["path"], whole["index_status"]) == (
            "https://example.invalid/mixed",
            "docs/mixed.txt",
            "indexed",
        )

        ranged = expect_json(search_api.fetch_document(mixed_id, offset=10, max_length=25), 200)
        assert ranged["content"] == mixed[10:35]
        assert (ranged["offset"], ranged["length"], ranged["next_offset"]) == (10, 25, 35)
        assert ranged["total_length"] == 2500

        pages: list[str] = []
        offset: int | None = 0
        while offset is not None:
            page = expect_json(
                search_api.fetch_document(mixed_id, offset=offset, max_length=700), 200
            )
            assert page["offset"] == offset and page["content"] == mixed[offset : offset + 700]
            pages.append(page["content"])
            offset = page["next_offset"]
        assert len(pages) == 4 and "".join(pages) == mixed, "paging must rebuild the body exactly"

        first_large = expect_json(search_api.fetch_document(large_id, max_length=100_000), 200)
        assert first_large["content"] == large[:100_000]
        assert (first_large["length"], first_large["total_length"]) == (100_000, 150_000)
        assert first_large["next_offset"] == 100_000
        rest = expect_json(
            search_api.fetch_document(
                large_id, offset=first_large["next_offset"], max_length=100_000
            ),
            200,
        )
        assert (rest["content"], rest["length"], rest["next_offset"]) == (
            large[100_000:],
            50_000,
            None,
        )

        too_long = expect_error(
            search_api.fetch_document(large_id, max_length=100_001),
            400,
            "invalid_request",
            expected_retryable=False,
        )
        assert too_long["details"]["errors"] == [{"field": "max_length", "reason": "range"}]


def test_fetch_beyond_the_end_extract_failed_and_truncated_documents(
    search_api: SearchApi, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-90)
    `offset` が本文の長さ以上(int64 の最大を含む)でも 200・`content=""` になること、本文が空の文書、
    `extract_failed`(`content`・`total_length` が `null`)、`truncated=true` の文書(範囲外の `offset` でも
    索引の値のまま)。int64 超の `offset` は 400。

    【前提と手順】
    前提: 専用の `source_id` に 4 件。NORMAL(本文 300 コードポイント)、EMPTY(本文が空文字)、
    BROKEN(`extract_failed`)、CUT(`truncated=true` の本文)。
    手順: NORMAL を `offset=300`・`offset=305`・`offset=9223372036854775807`・`offset=9223372036854775808`
    で。EMPTY を既定で。BROKEN を `offset=7` で。CUT を `offset=0` と範囲外の `offset` で。

    【期待する結果とその根拠】
    - NORMAL の範囲外: 200・`content=""`・`length=0`・`total_length=300`・`next_offset=null`・`offset` は要求値
      (S 4.3)。int64 の最大でも同じ。int64 超は 400(`offset`・`range`)。
    - EMPTY: 200・`content=""`・`total_length=0`・`next_offset=null`。
    - BROKEN: 200・`content=null`・`length=0`・`total_length=null`・`next_offset=null`・`offset` は 7・
      `truncated=false`・`index_status=extract_failed`(S 4.4)。
    - CUT: `truncated=true`(範囲外の `offset` でも)。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の `mget`(`source_includes`)が、`content` を持たない文書・空文字の文書に対して返す形を、
    api が S 4.2・4.4 のとおりに読み替えること。
    """
    normal_text = mixed_text(300)
    with synthetic_documents.owned_source("beyond") as source_id:
        normal_id, empty_id, broken_id, cut_id = synthetic_documents.write(
            source_id,
            [
                make_document("normal.txt", "通常", normal_text),
                make_document("empty.txt", "空の本文", ""),
                make_document("broken.txt", "抽出失敗", None),
                make_document("cut.txt", "切り詰め", "切り詰められた本文", truncated=True),
            ],
        )

        for offset in (300, 305, INT64_MAX):
            beyond = expect_json(search_api.fetch_document(normal_id, offset=offset), 200)
            assert (beyond["content"], beyond["length"], beyond["total_length"]) == ("", 0, 300), (
                f"offset={offset} is past the end: {beyond}"
            )
            assert (beyond["next_offset"], beyond["offset"]) == (None, offset)
        too_large = expect_error(
            search_api.fetch_document(normal_id, offset=INT64_MAX + 1),
            400,
            "invalid_request",
            expected_retryable=False,
        )
        assert too_large["details"]["errors"] == [{"field": "offset", "reason": "range"}]

        empty = expect_json(search_api.fetch_document(empty_id), 200)
        assert (empty["content"], empty["length"], empty["total_length"]) == ("", 0, 0)
        assert (empty["next_offset"], empty["index_status"]) == (None, "indexed")

        broken = expect_json(search_api.fetch_document(broken_id, offset=7), 200)
        assert_content_response(
            broken, document_id=broken_id, source_id=source_id, title="抽出失敗"
        )
        assert (broken["content"], broken["length"], broken["total_length"]) == (None, 0, None)
        assert (broken["next_offset"], broken["offset"], broken["truncated"]) == (None, 7, False)
        assert broken["index_status"] == "extract_failed"

        for offset in (0, 1000):
            cut = expect_json(search_api.fetch_document(cut_id, offset=offset), 200)
            assert cut["truncated"] is True, f"truncated stays as indexed (offset={offset}): {cut}"


def test_fetch_of_an_unknown_deleted_or_malformed_id_is_404_or_400(
    search_api: SearchApi, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-91)
    存在しない文書・削除済みの文書は 404 `document_not_found`(`retryable=false`)、形式が違う
    `document_id`(大文字・桁数違い・16 進以外)は 404 ではなく 400 `invalid_request`(`document_id`・
    `format`)であること。

    【前提と手順】
    前提: 専用の `source_id` に 1 件。
    手順: 存在する ID を取得(200)→ その `source_id` の文書を削除 → 同じ ID を取得。形式として正しい
    未登録の ID を取得。同じ ID の大文字・63 桁・65 桁・`g` を含む ID を取得。

    【期待する結果とその根拠】
    - 削除後と未登録の ID は 404 `document_not_found`(区別しない。S 4.3)。
    - 形式違反は 400 で `details.errors` が `document_id`・`format` の 1 件(大文字も 404 にしない。S 2.4)。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の `mget` の `found=false` が 404 に写ること、削除(`delete_by_query` + refresh)の後に
    実際に取得できなくなること。
    """
    with synthetic_documents.owned_source("missing") as source_id:
        (document_id,) = synthetic_documents.write(
            source_id, [make_document("m.txt", "消える文書", "すぐに消える本文")]
        )
        assert (
            expect_json(search_api.fetch_document(document_id), 200)["content"]
            == "すぐに消える本文"
        )
        synthetic_documents.delete_source(source_id)

        gone = expect_error(
            search_api.fetch_document(document_id),
            404,
            "document_not_found",
            expected_retryable=False,
        )
        assert gone["code"] == "document_not_found"
        never_written = compute_document_id(source_id, "never-written.txt")
        expect_error(
            search_api.fetch_document(never_written),
            404,
            "document_not_found",
            expected_retryable=False,
        )

        for malformed in (
            document_id.upper(),
            document_id[:63],
            document_id + "0",
            "g" + document_id[1:],
        ):
            error = expect_error(
                search_api.fetch_document(malformed),
                400,
                "invalid_request",
                expected_retryable=False,
            )
            assert error["details"]["errors"] == [{"field": "document_id", "reason": "format"}], (
                f"{malformed[:8]}...: {error}"
            )


# --- SEP-03 ---


def _optional_instant(value: str | None) -> datetime | None:
    return None if value is None else parse_instant(value)


def expected_source_rows(opensearch: OpenSearchProbe) -> list[dict[str, Any]]:
    """SEP-03 の全行の期待値を、`loreley-sources`・`loreley-jobs`・検索インデックスの直読みだけで作る。

    `last_crawl` は `queued_at` が最新の `crawl` ジョブ(同時刻は `job_id` の昇順で先頭)の保存値、
    `last_completed_at` は成功・一部成功の `crawl` ジョブの `finished_at` の最大値、`document_count` は
    `index_status` を問わない `source_id` ごとの件数(0 件は 0)。行は `source_id` の昇順。
    """
    rows: list[dict[str, Any]] = []
    for config in opensearch.source_config_records():
        source_id = config["_id"]
        record = config["_source"]
        crawls = [
            job
            for job in opensearch.job_records_of(source_id)
            if job["_source"]["job_type"] == "crawl"
        ]
        last_crawl = None
        if crawls:
            newest_queued_at = max(job["_source"]["queued_at"] for job in crawls)
            latest = min(
                (job for job in crawls if job["_source"]["queued_at"] == newest_queued_at),
                key=lambda job: str(job["_id"]),
            )["_source"]
            last_crawl = {
                "status": latest["status"],
                "started_at": _optional_instant(latest.get("started_at")),
                "finished_at": _optional_instant(latest.get("finished_at")),
            }
        completed_at = [
            parse_instant(job["_source"]["finished_at"])
            for job in crawls
            if job["_source"]["status"] in COMPLETED_STATUSES
        ]
        rows.append(
            {
                "source_id": source_id,
                "connector_type": record["connector_type"],
                "description": record.get("description"),
                "status": record["status"],
                "document_count": opensearch.count_source_documents(source_id),
                "last_crawl": last_crawl,
                "last_completed_at": max(completed_at, default=None),
            }
        )
    return sorted(rows, key=lambda row: row["source_id"])


def without_description(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{key: value for key, value in row.items() if key != "description"} for row in rows]


def listed_source_rows(
    items: list[dict[str, Any]], scalar_keys: tuple[str, ...] = SEARCH_SCALAR_KEYS
) -> list[dict[str, Any]]:
    """SEP-03・EP-01 の `items` から共通の項目だけを取り、`expected_source_rows` と比べられる形
    (日時は `datetime`)にする。EP-01 にだけある項目(`delete_job`・`unavailable` など)は捨てる。"""
    rows = []
    for item in items:
        last_crawl = item["last_crawl"]
        rows.append(
            {
                **{key: item[key] for key in scalar_keys},
                "last_crawl": None
                if last_crawl is None
                else {
                    "status": last_crawl["status"],
                    "started_at": _optional_instant(last_crawl["started_at"]),
                    "finished_at": _optional_instant(last_crawl["finished_at"]),
                },
                "last_completed_at": _optional_instant(item["last_completed_at"]),
            }
        )
    return rows


def test_source_list_matches_the_direct_computation_and_the_admin_listing(
    api: AdminApi,
    search_api: SearchApi,
    opensearch: OpenSearchProbe,
    synthetic_documents: SyntheticDocumentWriter,
    registered_source: SourceDirectory,
) -> None:
    """【何を確認するか】(SIT-92)
    SEP-03 の全行の `document_count`・`last_crawl`・`last_completed_at`(・`connector_type`・`description`・
    `status`)が、OpenSearch を直接読んで独立に計算した値と一致し、Admin の EP-01 の共通の項目とも一致する
    こと。`extract_failed` を含む全文書を数えること。行は `source_id` の昇順で、キーは S 5.2 の項目だけ。

    【前提と手順】
    前提: クロール済みのソース C(md 1 件。実パイプライン)と、登録だけで、合成文書(`indexed` 2 件・
    `extract_failed` 1 件)を書いたソース S(`source_id` は `it-search-` で始まる)。それまでのテストが作った
    すべてのソースも行になる。
    手順: SEP-03 と EP-01 を呼ぶ。`loreley-sources`・`loreley-jobs`・検索インデックスを直読みして期待値を作り、
    一致するまで(書き込みの反映の遅れの分だけ)待つ。

    【期待する結果とその根拠】
    - 全行が直読みの期待値と一致(`last_crawl` は `queued_at` が最新の `crawl` ジョブの保存値、
      `last_completed_at` は成功・一部成功の `finished_at` の最大値。S 5.2・SC 8.1)。C は
      `last_crawl.status=succeeded`・`last_completed_at` が `last_crawl.finished_at`・`document_count=1`、
      S は `last_crawl=null`・`last_completed_at=null`・`document_count=3`。
    - EP-01 の同じ行と、共通の項目(`source_id`・`connector_type`・`status`・`document_count`・
      `last_crawl` の `status`・`started_at`・`finished_at`・`last_completed_at`)が一致(SC 8.3)。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の `terms` 集計・`top_hits`・`max` 集計の読み取りが、Admin と同じ値になること(SC 8.2)。
    """
    crawled = registered_source
    crawled.write("sep03.md", b"# sep03\n\ntext for the source list\n")
    run_crawl(api, opensearch, crawled.source_id)

    with synthetic_documents.owned_source("sources") as source_id:
        registered_only = SourceDirectory(source_id)
        registered_only.create()
        try:
            register_source(api, registered_only, description="合成文書のソース\n2 行目")
            synthetic_documents.write(
                source_id,
                [
                    make_document("s1.txt", "indexed one", "本文その 1"),
                    make_document("s2.txt", "indexed two", "本文その 2"),
                    make_document("s3.txt", "extract failed", None),
                ],
            )

            def snapshot() -> tuple[
                dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]
            ]:
                body = expect_json(search_api.list_sources(), 200)
                admin_items = expect_json(api.list_sources(), 200)["items"]
                return (
                    body,
                    listed_source_rows(body["items"]),
                    listed_source_rows(admin_items, ADMIN_SCALAR_KEYS),
                    expected_source_rows(opensearch),
                )

            body, actual_rows, admin_rows, expected_rows = poll_until(
                snapshot,
                lambda state: state[1] == state[3] and state[2] == without_description(state[3]),
                timeout_secs=READ_LAG_TIMEOUT_SECONDS,
                poll_interval_secs=READ_LAG_POLL_INTERVAL_SECONDS,
                what="SEP-03 and Admin EP-01 matching the direct computation",
            )
        finally:
            registered_only.cleanup()

    assert set(body) == {"items"}, f"SEP-03 has only items: {set(body)}"
    for item in body["items"]:
        assert set(item) == SOURCE_ITEM_KEYS, f"a row must have the 7 keys: {set(item)}"
        assert item["last_crawl"] is None or set(item["last_crawl"]) == LAST_CRAWL_KEYS
    ids = [row["source_id"] for row in actual_rows]
    assert ids == sorted(ids), "rows must be in ascending source_id order"

    rows = {row["source_id"]: row for row in actual_rows}
    crawled_row = rows[crawled.source_id]
    assert crawled_row["last_crawl"]["status"] == "succeeded"
    assert crawled_row["last_completed_at"] == crawled_row["last_crawl"]["finished_at"]
    assert crawled_row["document_count"] == 1
    synthetic_row = rows[source_id]
    assert (synthetic_row["last_crawl"], synthetic_row["last_completed_at"]) == (None, None)
    # 合成文書は削除後に数が 0 になるが、ここは削除前に読んだスナップショット
    assert synthetic_row["document_count"] == 3, "extract_failed documents are counted too"
    assert synthetic_row["description"] == "合成文書のソース\n2 行目"
    assert actual_rows == expected_rows
    assert admin_rows == without_description(expected_rows)


# --- 実パイプラインのスモーク ---


def test_a_document_indexed_by_the_real_pipeline_is_searchable_with_an_nfc_title(
    api: AdminApi,
    search_api: SearchApi,
    opensearch: OpenSearchProbe,
    registered_source: SourceDirectory,
) -> None:
    """【何を確認するか】(SIT-93。実パイプラインのスモーク 1 本。SAPI-U-13・SAA-U-3)
    実 Crawler・実 Indexer で 1 件登録した文書を、Search API で検索・取得できること。ファイル名が NFD
    (濁点が結合文字)でも、`title`・`path` が NFC で索引され、NFC の `q` が当たること(NFD の `q` も、
    api が NFC にして当てること)。

    【前提と手順】
    前提: 登録済みのソース。NFD のファイル名(`ガイドライン手順.md` を NFD にしたもの)の md を 1 件置く。
    手順: クロール(EP-06)→ 完了を待つ。`source_ids` で絞って、NFC の `q`・NFD の `q`・本文の語で SEP-01、
    SEP-02 で全文を取る。OpenSearch の `_source` を直接読む。

    【期待する結果とその根拠】
    - 前提の確認: ホストのディレクトリが NFD の名前を保持している(でなければ、この確認は意味を持たない)。
    - SEP-01(NFC の `q`)で 1 件当たり、`title`・`path` が NFC(`unicodedata.is_normalized`)、
      `document_id` が独立実装(NFC 正規化したパスのハッシュ)と一致(SC 4.6)。NFD の `q` も同じ文書に当たる。
    - 本文の語で当たり、`digest` がその語を含む。SEP-02 の `content` が OpenSearch の `_source.content` と
      一致し、`total_length` がその長さ。`_source.title`・`external_id`・`path` が NFC(SAPI-U-13。Crawler の
      コネクタが `title`・`path` を NFC にし、Indexer が `external_id` を NFC にする)。

    【単体テストでは確認できず実機で確認する点】
    Crawler → Indexer → OpenSearch の実際の経路で、`title` が NFC で索引されること(Search の `q` の NFC 化が、
    索引と一致する前提の実機確認)。
    """
    directory = registered_source
    nfc_name = "ガイドライン手順.md"
    nfd_name = unicodedata.normalize("NFD", nfc_name)
    assert nfd_name != nfc_name
    unique_word = f"smokeword{unique_id('s').split('-')[-1]}"
    directory.write(nfd_name, f"# 手順書\n\n{unique_word} を含む本文です。\n".encode())
    assert nfd_name in [path.name for path in directory.host_path.iterdir()], (
        "the host file system must keep the NFD name for this check to mean anything"
    )

    run_crawl(api, opensearch, directory.source_id)
    nfc_query = nfc_name.removesuffix(".md")
    nfd_query = unicodedata.normalize("NFD", nfc_query)

    def search_by_title() -> dict[str, Any]:
        return search_body(search_api, q=nfc_query, source_ids=[directory.source_id])

    body = poll_until(
        search_by_title,
        lambda result: result["total"] == 1,
        timeout_secs=READ_LAG_TIMEOUT_SECONDS,
        poll_interval_secs=READ_LAG_POLL_INTERVAL_SECONDS,
        what="SEP-01 finding the crawled document by its NFC title",
    )
    (item,) = body["items"]
    assert item["document_id"] == directory.document_id_of(nfd_name), "document_id (NFC path hash)"
    assert unicodedata.is_normalized("NFC", item["title"]) and item["title"] == nfc_name
    assert item["path"] == nfc_name and item["index_status"] == "indexed"

    by_nfd = search_body(search_api, q=nfd_query, source_ids=[directory.source_id])
    assert hit_ids(by_nfd) == [item["document_id"]], "an NFD q must be normalized to NFC"
    by_word = search_body(search_api, q=unique_word, source_ids=[directory.source_id])
    assert hit_ids(by_word) == [item["document_id"]]
    assert unique_word in "".join(by_word["items"][0]["digest"])

    stored = opensearch.fetch_source(SEARCH_INDEX, item["document_id"])
    assert stored is not None
    for field in ("title", "external_id", "path"):
        assert unicodedata.is_normalized("NFC", stored[field]), (
            f"{field} must be NFC: {stored[field]!r}"
        )
    fetched = expect_json(search_api.fetch_document(item["document_id"]), 200)
    assert fetched["content"] == stored["content"] and unique_word in fetched["content"]
    assert (fetched["total_length"], fetched["length"]) == (len(stored["content"]),) * 2
    observed(
        "SIT-93 SAPI-U-13 title/path/external_id are NFC in the index",
        {
            field: unicodedata.is_normalized("NFC", stored[field])
            for field in ("title", "path", "external_id")
        },
    )
    observed(
        "SIT-93 SAPI-U-13 file name on the host is NFD / indexed title is NFC",
        (nfd_name in [p.name for p in directory.host_path.iterdir()], stored["title"] == nfc_name),
    )


def test_japanese_text_in_an_office_document_is_searchable_and_fetchable(
    api: AdminApi,
    search_api: SearchApi,
    opensearch: OpenSearchProbe,
    registered_source: SourceDirectory,
) -> None:
    """【何を確認するか】(SIT-97)
    実 Crawler・実 Indexer で登録した docx の日本語の本文が、Search API で検索でき、取得できること。

    【前提と手順】
    前提: 登録済みのソースに `samples/sample.docx` を置く。
    手順: クロール(EP-06)→ 完了を待つ。`source_ids` で絞って、本文の日本語で SEP-01、SEP-02 で全文を取る。

    【期待する結果とその根拠】
    - SEP-01 で 1 件当たり、`index_status=indexed`、`digest` が本文の語を含む。
    - SEP-02 の `content` が、段落を行、表のセルをタブで区切った本文(indexer-architecture-v0.14 4.5.2・
      4.5.3)。

    【単体テストでは確認できず実機で確認する点】
    ファイルの取得から Indexer の抽出・索引を経て、Search API の検索に当たるまでがつながること。
    """
    directory = registered_source
    directory.write("travel.docx", (SAMPLES_DIR / "sample.docx").read_bytes())
    run_crawl(api, opensearch, directory.source_id)

    body = poll_until(
        lambda: search_body(search_api, q="出張旅費の精算", source_ids=[directory.source_id]),
        lambda result: result["total"] == 1,
        timeout_secs=READ_LAG_TIMEOUT_SECONDS,
        poll_interval_secs=READ_LAG_POLL_INTERVAL_SECONDS,
        what="SEP-01 finding the crawled docx by a Japanese phrase of its body",
    )

    (item,) = body["items"]
    assert item["document_id"] == directory.document_id_of("travel.docx"), item
    assert (item["title"], item["index_status"]) == ("travel.docx", "indexed"), item
    assert "出張旅費" in "".join(item["digest"]), item["digest"]
    fetched = expect_json(search_api.fetch_document(item["document_id"]), 200)
    assert fetched["content"] == (
        "出張旅費の規程\n"
        "出張旅費の精算は翌月末までに申請してください。docxmarkerzeta\n"
        "項目\t担当\n"
        "承認者\t経理部長"
    ), fetched["content"]


# --- 設計が値を定めていない箇所の観察 ---


def distinct_characters(start: int, count: int, *, joiner: str = "") -> str:
    return "".join(chr(start + number) + joiner for number in range(count))


# `q` の上限(NFC 後のコードポイント数。S 2.7)。結合テストはアプリのコードを import しない。
MAX_KEYWORD_LENGTH = 100
# NFKC で 18 文字(空白で区切られた 4 語)に展開される文字。100 個で、本文のハイライトの 2-gram が
# OpenSearch の `max_clause_count`(既定 1,024)を超える(既知の制限。S の SAPI-P-49)。
EXPANDING_CHARACTER = "\ufdfa"


def test_a_max_length_q_hits_its_document_and_only_the_known_input_gives_503(
    search_api: SearchApi, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-94。search-api-architecture 13.3 の「最大長」)
    NFC 後に 100 コードポイントの `q` が、複数の語や gram に展開される入力でも、OpenSearch の
    `max_clause_count`(既定 1,024)を超えずに、実 API(ハイライトつき)で 200 になり、その入力を本文に
    含む文書が当たること。既知の制限の 100 個の `ﷺ` は、それを本文に含む文書があるとき 503
    `unavailable` になること。101 コードポイントは 400。

    【前提と手順】
    前提: 専用の `source_id` に、入力ごとに 1 件(本文にその入力を含む)。
    手順: (a) 異なる漢字 100 字、(b) 100 個の `㍿`、(c) 結合文字(U+3099)つきの漢字 50 組、(d) 空白区切りの
    1 文字の語 50 個(99 コードポイント)、(e) 異なる絵文字 100 個を、`source_ids` のフィルタつきで送る。
    次に 100 個の `ﷺ` を、それを含む文書を書く前と後に送る。101 コードポイントの `q` を送る。

    【期待する結果とその根拠】
    - (a)〜(e) は 200 で、その入力の文書が当たる(`q` 全体の連続が本文にある。S 3.2 の (B))。
    - 100 個の `ﷺ` は、含む文書があるとき 503 `unavailable`・`retryable=true`(本文のハイライトが gram ごとに
      展開されて上限を超える。SC 4.9)。制限が変わったら、このテストで気づける。含む文書がないときの
      結果は記録する。
    - 101 コードポイントは 400 `invalid_request`(`q`・`range`)。
    - 所要時間は `[observed]` に記録する(合否なし)。OpenSearch の `max_clause_count` は既定のままなので、
      設定値は検査しない。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch のアナライザの展開と、rewrite 後の節の数の上限。
    """
    inputs = {
        "kanji_100": distinct_characters(0x4E00, 100),
        "square_kabushikigaisha_100": "\u337f" * 100,
        "kanji_with_combining_50": distinct_characters(0x5000, 50, joiner="\u3099"),
        "one_char_words_50": " ".join(distinct_characters(0x6000, 50)),
        "emoji_100": distinct_characters(0x1F300, 100),
    }
    with synthetic_documents.owned_source("clause") as source_id:
        written = synthetic_documents.write(
            source_id,
            [make_document(f"{label}.txt", label, f"前置き。{q}") for label, q in inputs.items()],
        )
        results: dict[str, Any] = {}
        for (label, q), document_id in zip(inputs.items(), written, strict=True):
            assert len(unicodedata.normalize("NFC", q)) <= MAX_KEYWORD_LENGTH, label
            started = time.monotonic()
            body = search_body(search_api, q=q, source_ids=[source_id])
            results[label] = {
                "code_points": len(q),
                "total": body["total"],
                "secs": round(time.monotonic() - started, 3),
            }
            assert document_id in hit_ids(body), f"{label}: its document must be a hit: {body}"

        expanding = EXPANDING_CHARACTER * MAX_KEYWORD_LENGTH
        without_document = search_api.search_documents(q=expanding, source_ids=[source_id])
        synthetic_documents.write(
            source_id, [make_document("expanding.txt", "expanding", f"前置き。{expanding}")]
        )
        started = time.monotonic()
        with_document = search_api.search_documents(q=expanding, source_ids=[source_id])
        expect_error(with_document, 503, "unavailable", expected_retryable=True)
        results["expanding_100"] = {
            "status_without_a_matching_document": without_document.status_code,
            "status_with_a_matching_document": with_document.status_code,
            "secs": round(time.monotonic() - started, 3),
        }

        too_long = expect_error(
            search_api.search_documents(q=inputs["kanji_100"] + "字", source_ids=[source_id]),
            400,
            "invalid_request",
            expected_retryable=False,
        )
        assert too_long["details"]["errors"] == [{"field": "q", "reason": "range"}]
        observed("SIT-94 q at the maximum length", results)


def test_a_very_long_url_is_observed_on_the_api_directly(
    search_api: SearchApi, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-95。SAA-U-8。観察)
    api(uvicorn)に直接送った長い URL(リクエスト行)の挙動を、`[observed]` に記録する。`web`(Nginx)は
    約 8 KiB で 414 を返す(0004 B-8)ので、この観察は Nginx を通さない場合の上限を知るためのもの。

    【前提と手順】
    手順: `source_ids` を 50 件(各 256 文字。契約の最大)にして約 13 KiB の URL、未知のクエリパラメータ名を
    伸ばして約 8 KiB・20 KiB・60 KiB の URL(httpx は 64 KiB 超の URL を送れない) を送る。

    【期待する結果とその根拠】
    - assertion は、HTTP の応答が返ること(接続断・例外でない)で、ステータスが 500 でないこと。
      ステータス・本文の先頭・URL の長さを `[observed]` に出す(設計は値を定めていない)。
    """
    long_ids = [("a" + str(number).zfill(3)).ljust(256, "x") for number in range(50)]
    attempts = {
        "source_ids_50x256": {"source_ids": long_ids},
        "unknown_param_8KiB": {"extra_query": [("p" * 8_000, "1")]},
        "unknown_param_20KiB": {"extra_query": [("p" * 20_000, "1")]},
        "unknown_param_60KiB": {"extra_query": [("p" * 60_000, "1")]},
    }
    summary: dict[str, Any] = {}
    for label, query in attempts.items():
        try:
            response = search_api.search_documents(**query)
        except httpx.HTTPError as error:
            raise AssertionError(f"{label}: no HTTP response ({error!r})") from error
        summary[label] = {
            "url_chars": len(str(response.request.url)) - len(ADMIN_API_URL),
            "status": response.status_code,
            "body_head": response.text[:80],
        }
        assert response.status_code != 500, f"{label}: must not be a 500: {response.text[:200]}"
    observed(f"SIT-95 SAA-U-8 long URL on {SEARCH_API_PREFIX}/documents (api direct)", summary)
