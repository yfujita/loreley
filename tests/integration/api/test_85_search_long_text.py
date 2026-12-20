"""SIT-100〜SIT-102: 5 MiB 級の本文に対する Search API の機能(検索・取得・切り出し)。

環境変数 `LORELEY_IT_SEARCH_HEAVY=1` のときだけ動く(未設定なら skip。スクリプトと CI は渡さない。
5 MiB 級の文書は Docker のメモリ(約 4 GB)を使い、時間もかかるため。ローカルの P6 では必ず有効にして
実行する)。有効なのに安全条件・スタックの状態などで実行できないときは、skip ではなく失敗にする。

目的:
    search-api-architecture 13.6 は、5 MiB 級の本文の検索(ハイライトあり)・取得・切り出しが
    **機能として成功する**ことを求める(200 か、429 由来の 503 `unavailable`・`retryable=true`)。
    所要時間・429 の頻度・メモリは合否に含めない(`test_86_search_measurements.py` が観測だけ行う)。
      - SIT-100: 先頭・中央・末尾の当たりを、キーワード検索(ハイライトあり)で見つけられる(3 種類の本文)
      - SIT-101: キーワードなしの検索(ハイライトあり)が、3 文書とも成功する
      - SIT-102: 取得(SEP-02)の切り出しとページ送りが、5 MiB 級の本文を欠けなく復元する
    合格条件: 200 で応答の形・内容が正しいこと。許容する例外は、**429 由来と裏付けられた** 503
    `unavailable`・`retryable=true` だけ(0004 S1。api のログの `opensearch read failed ... status=429`
    の行で裏付ける。裏付けられない 503・500・応答の破損・不正な JSON は失敗)。許容した 503 は、
    少し待って送り直す(送り直しても 503 が続けば、検証できないので失敗)。

合成文書:
    専用の `source_id`(`it-search-heavy-...`)に、約 5 MiB の本文 3 件(日本語の文章・英語の文章・
    漢字だけの連続)を、`SyntheticDocumentWriter`(安全条件つき)で Bulk 投入し、テストの後に消す。
    本文の先頭・中央・末尾に、その本文だけが持つ当たりの語を 1 回ずつ置く(support.py の
    `LONG_TEXT_MARKERS`)。漢字だけの連続は、`digest` が本文全体(約 1.75M コードポイント)になりうる
    最悪の形(P6b の実測。区切りのない同じ文字種の連続は、OpenSearch の断片が本文全体になる。API が
    `digest` の 1 断片を 300 コードポイントに切る)。

参照する設計書の章:
    - search-api-architecture-v0.2.md 13.6(長文)・5(ハイライト)・6(取得)・10.1(429)、
      search-api-architecture-v0.3.md 13.6(長文の索引化と、`q`・目印の作り方)
    - search-api-v0.2.md 3(SEP-01)・4(SEP-02)・6.4(R-1・R-2)

扱うシナリオ: SIT-100〜SIT-102(各テストの docstring)
"""

import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import pytest

from support import (
    LONG_TEXT_KINDS,
    POSITIONS,
    SKIP_REASON_HEAVY,
    ApiLogReader,
    LongText,
    OpenSearchProbe,
    RejectionObserver,
    SearchApi,
    SyntheticDocument,
    SyntheticDocumentWriter,
    Unavailable429Tolerance,
    expect_json,
    is_search_heavy_enabled,
    make_long_text,
    observed,
)

pytestmark = pytest.mark.skipif(not is_search_heavy_enabled(), reason=SKIP_REASON_HEAVY)

SEARCH_RESPONSE_KEYS = {"items", "total", "limit", "offset"}
SEARCH_ITEM_KEYS = {
    "document_id",
    "source_id",
    "title",
    "digest",
    "summary",
    "url",
    "path",
    "index_status",
    "source_updated_at",
    "score",
}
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
DEFAULT_MAX_LENGTH = 10_000
# `digest` の 1 断片の最大長(S 2.7。契約の上限)。結合テストはアプリのコードを import しない。
MAX_DIGEST_FRAGMENT_LENGTH = 300
PAGE_MAX_LENGTH = 100_000


@dataclass(frozen=True)
class HeavyDocument:
    document_id: str
    title: str
    text: LongText


@dataclass(frozen=True)
class HeavyCorpus:
    source_id: str
    documents: dict[str, HeavyDocument]


@pytest.fixture(scope="module")
def heavy_corpus(synthetic_documents: SyntheticDocumentWriter) -> Iterator[HeavyCorpus]:
    """専用の `source_id` に 5 MiB 級の文書 3 件(`LONG_TEXT_KINDS` の順)。モジュールの最後に消す。"""
    texts = {kind: make_long_text(kind) for kind in LONG_TEXT_KINDS}
    for kind, text in texts.items():
        observed(
            f"5 MiB corpus {kind}",
            {"code_points": len(text.content), "utf8_bytes": text.utf8_bytes},
        )
    with synthetic_documents.owned_source("heavy") as source_id:
        written: list[str] = []
        write_seconds: dict[str, float] = {}
        # 1 件ずつ書いて、本文の種類ごとの索引化の時間を記録する(search-api-architecture 13.6)。
        for index, (kind, text) in enumerate(texts.items()):
            document = SyntheticDocument(
                external_id=f"{kind}.txt",
                title=f"{kind} の長文",
                content=text.content,
                source_updated_at=datetime(2026, 12, 1 + index, tzinfo=UTC),
            )
            started = time.monotonic()
            written += synthetic_documents.write(source_id, [document])
            write_seconds[kind] = round(time.monotonic() - started, 2)
        observed("5 MiB corpus write and refresh seconds", write_seconds)
        yield HeavyCorpus(
            source_id=source_id,
            documents={
                kind: HeavyDocument(
                    document_id=document_id, title=f"{kind} の長文", text=texts[kind]
                )
                for kind, document_id in zip(texts, written, strict=True)
            },
        )


@pytest.fixture
def tolerance(opensearch: OpenSearchProbe) -> Iterator[Unavailable429Tolerance]:
    """このテストで許容した 429 由来の 503 と、429 の観測(テストの最後に `[observed]` で出す)。"""
    tolerance = Unavailable429Tolerance(RejectionObserver(opensearch, ApiLogReader()))
    yield tolerance
    delta = tolerance.summary()
    observed(
        "429-caused 503 tolerated in this test",
        {
            "tolerated_503_responses": tolerance.tolerated_responses,
            "final_failures_status_429_in_api_log": delta.final_failures_429,
            "final_failures_timeout_in_api_log": delta.final_failures_timeout,
            "final_failures_other_in_api_log": delta.final_failures_other,
            "opensearch_search_rejected_delta": delta.search_rejected,
            "opensearch_breaker_tripped_delta": delta.breaker_tripped,
        },
    )


def assert_search_body(body: dict[str, Any]) -> None:
    assert set(body) == SEARCH_RESPONSE_KEYS, f"the SEP-01 body must have 4 keys: {set(body)}"
    for item in body["items"]:
        assert set(item) == SEARCH_ITEM_KEYS, f"an item must have the 10 keys: {set(item)}"


def assert_digest_is_plain_parts_of(digest: Any, content: str, what: str) -> list[str]:
    """`digest` が空でない文字列の配列で、各断片が本文の連続した一部(強調の印のないプレーン)で、
    300 コードポイント以下。"""
    assert isinstance(digest, list) and digest, f"{what}: digest must be a non-empty list"
    assert all(isinstance(fragment, str) and fragment for fragment in digest), (
        f"{what}: every fragment must be a non-empty string"
    )
    for fragment in digest:
        assert fragment in content, (
            f"{what}: a fragment of {len(fragment)} chars is not in the body"
        )
        assert len(fragment) <= MAX_DIGEST_FRAGMENT_LENGTH, (
            f"{what}: a fragment of {len(fragment)} chars exceeds {MAX_DIGEST_FRAGMENT_LENGTH}"
        )
    return list(digest)


@pytest.mark.parametrize("position", POSITIONS)
@pytest.mark.parametrize("kind", LONG_TEXT_KINDS)
def test_keyword_search_finds_a_marker_anywhere_in_a_5mib_body(
    kind: str,
    position: str,
    heavy_corpus: HeavyCorpus,
    search_api: SearchApi,
    tolerance: Unavailable429Tolerance,
) -> None:
    """【何を確認するか】(SIT-100。search-api-architecture 13.6 の 1 行目)
    約 5 MiB の本文の先頭・中央・末尾にある語を、キーワード検索(ハイライトあり)で見つけられること。

    【前提と手順】
    前提: 専用の `source_id` に、約 5 MiB の本文 3 件(日本語の文章・英語の文章・漢字だけの連続)。
    各本文は、先頭・中央・末尾に、その本文だけが持つ当たりの語を 1 回ずつ持つ(漢字だけの連続は
    漢字 2 文字。support.py の `LONG_TEXT_MARKERS`)。
    手順: 位置ごとの当たりの語を `q`、`source_ids` を専用の 1 つにして SEP-01 を呼ぶ。

    【期待する結果とその根拠】
    - 200 で、`total`=1・`items` が 1 件(対象の文書)・項目は 10 個すべて。429 由来の 503 は許容する
      (裏付けは `Unavailable429Tolerance`。許容した場合は送り直す)。
    - `digest` は空でない文字列の配列で、各断片が本文の連続した一部(強調の印のないプレーン)で、
      300 コードポイント以下(API が切る。SC 5.4)、当たりの語を含む(5 MiB 級の本文の後ろの方の当たりも、
      `offsets` で取れ、切り出しの窓に入る)。漢字だけの連続(`ja_unbroken`)は、OpenSearch の断片が本文全体
      (約 175 万コードポイント)でも、先頭・中央・末尾のどの当たりも窓に入る。
    - 応答の JSON が壊れずに読め、`content`(本文)は含まれない(`_source` から除く)。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の unified ハイライタが、5 MiB 級の本文の末尾の当たりまで処理できること、本文全体に
    及ぶ断片でも api が当たり位置を保って 300 コードポイントに切り、応答が壊れないこと(`digest` の長さは
    `[observed]` に記録する)。
    """
    document = heavy_corpus.documents[kind]
    marker = document.text.markers[position]
    started = time.perf_counter()
    response = tolerance.send(
        lambda: search_api.search_documents(q=marker, source_ids=[heavy_corpus.source_id]),
        f"search {kind}/{position}",
    )
    elapsed_ms = (time.perf_counter() - started) * 1000
    body = expect_json(response, 200)
    assert_search_body(body)
    assert body["total"] == 1, (
        f"{kind}/{position}: exactly one document must match: {body['total']}"
    )
    (item,) = body["items"]
    assert item["document_id"] == document.document_id
    assert item["source_id"] == heavy_corpus.source_id
    assert item["title"] == document.title
    assert item["index_status"] == "indexed"
    digest = assert_digest_is_plain_parts_of(
        item["digest"], document.text.content, f"{kind}/{position}"
    )
    assert marker in "".join(digest), (
        f"{kind}/{position}: the digest must contain the matched word {marker!r}"
    )
    observed(
        f"SIT-100 {kind}/{position}",
        {
            "digest_fragment_lengths": [len(fragment) for fragment in digest],
            "response_bytes": len(response.content),
            "elapsed_ms_including_retries": round(elapsed_ms, 1),
        },
    )


def test_keyword_less_search_with_highlight_succeeds_for_all_5mib_bodies(
    heavy_corpus: HeavyCorpus, search_api: SearchApi, tolerance: Unavailable429Tolerance
) -> None:
    """【何を確認するか】(SIT-101。search-api-architecture 13.6。SAA-U-4 の機能面)
    キーワードなしの検索(`source_ids` だけ。ハイライトあり)が、5 MiB 級の本文 3 件に対して成功し、
    `digest` が各本文の先頭の一部であること。

    【前提と手順】
    前提: SIT-100 と同じ 3 件。
    手順: `q` なし・`source_ids` を専用の 1 つで SEP-01 を呼ぶ(既定の `limit`=20)。

    【期待する結果とその根拠】
    - 200 で `total`=3、`items` 3 件(更新日時の降順)。429 由来の 503 は許容する(送り直す)。
    - 各 `digest` は空でない文字列の配列で、各断片が本文の連続した一部で 300 コードポイント以下、
      先頭の断片は本文の先頭から始まる(キーワードなしは本文の先頭を返す。SC 5.3)。漢字だけの連続
      (`ja_unbroken`。OpenSearch の断片が本文全体)は、本文の先頭の 300 コードポイントそのもの
      (目印がないので先頭から。SC 5.4)。応答の形・JSON が壊れていない。

    【単体テストでは確認できず実機で確認する点】
    5 MiB 級の `_source` を読んで先頭のハイライトを作る処理が、3 件同時でも成功すること。
    """
    started = time.perf_counter()
    response = tolerance.send(
        lambda: search_api.search_documents(source_ids=[heavy_corpus.source_id]),
        "keyword-less search",
    )
    elapsed_ms = (time.perf_counter() - started) * 1000
    body = expect_json(response, 200)
    assert_search_body(body)
    assert body["total"] == len(LONG_TEXT_KINDS)
    by_id = {
        document.document_id: (kind, document) for kind, document in heavy_corpus.documents.items()
    }
    assert {item["document_id"] for item in body["items"]} == set(by_id)
    lengths: dict[str, list[int]] = {}
    for item in body["items"]:
        kind, document = by_id[item["document_id"]]
        digest = assert_digest_is_plain_parts_of(item["digest"], document.text.content, kind)
        assert document.text.content.startswith(digest[0]), (
            f"{kind}: the first fragment is the head"
        )
        if kind == "ja_unbroken":
            assert digest[0] == document.text.content[:MAX_DIGEST_FRAGMENT_LENGTH], (
                f"{kind}: without a keyword the digest is the first {MAX_DIGEST_FRAGMENT_LENGTH} "
                "code points of the body"
            )
        lengths[kind] = [len(fragment) for fragment in digest]
    observed(
        "SIT-101 keyword-less search",
        {
            "digest_fragment_lengths": lengths,
            "response_bytes": len(response.content),
            "elapsed_ms_including_retries": round(elapsed_ms, 1),
        },
    )


@pytest.mark.parametrize("kind", LONG_TEXT_KINDS)
def test_fetch_ranges_and_pages_rebuild_the_whole_5mib_body(
    kind: str,
    heavy_corpus: HeavyCorpus,
    search_api: SearchApi,
    tolerance: Unavailable429Tolerance,
) -> None:
    """【何を確認するか】(SIT-102。search-api-architecture 13.6。SEP-02)
    5 MiB 級の本文を、既定の取得・範囲指定・ページ送り(`next_offset`)で、コードポイント単位に欠け
    なく取得できること。

    【前提と手順】
    前提: SIT-100 と同じ 3 件(`kind` ごとに 1 テスト)。
    手順: (1) 既定(`offset`・`max_length` なし)。(2) `max_length`=100,000 で `next_offset` をたどり、
    全ページを連結する。(3) 中央の当たりの 10 コードポイント手前から 100 コードポイント。(4) 末尾の
    50 コードポイント。

    【期待する結果とその根拠】
    - どれも 200(429 由来の 503 は許容し、送り直す)で、項目は 12 個すべて。`total_length` は
      投入した本文のコードポイント数と一致する。
    - (1) `content` は本文の先頭 10,000 コードポイント、`next_offset`=10,000。
    - (2) 各ページが `text[offset:offset + 100000]` と一致し、`next_offset` は `offset + length`
      (最後は `null`)。連結した本文が、投入した本文と完全に一致する。
    - (3) 範囲が `text[off:off + 100]` と一致し、当たりの語を含む。(4) 末尾が一致し、`next_offset`
      は `null`。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の `mget` で読んだ 5 MiB 級の本文(UTF-8 で約 5.2 MB。サロゲートペアや結合文字は
    含まない合成文)を、api がコードポイント単位で切り出して欠けなく返すこと。
    """
    document = heavy_corpus.documents[kind]
    text = document.text.content

    def fetch(offset: int | None = None, max_length: int | None = None) -> dict[str, Any]:
        response = tolerance.send(
            lambda: search_api.fetch_document(
                document.document_id, offset=offset, max_length=max_length
            ),
            f"fetch {kind} offset={offset} max_length={max_length}",
        )
        body = expect_json(response, 200)
        assert set(body) == CONTENT_KEYS, f"the SEP-02 body must have 12 keys: {set(body)}"
        assert body["document_id"] == document.document_id
        assert body["total_length"] == len(text)
        assert body["truncated"] is False
        return dict(body)

    first = fetch()
    assert first["content"] == text[:DEFAULT_MAX_LENGTH]
    assert (first["offset"], first["length"]) == (0, DEFAULT_MAX_LENGTH)
    assert first["next_offset"] == DEFAULT_MAX_LENGTH

    pages: list[str] = []
    offset: int | None = 0
    while offset is not None:
        page = fetch(offset, PAGE_MAX_LENGTH)
        expected = text[offset : offset + PAGE_MAX_LENGTH]
        assert page["offset"] == offset and page["content"] == expected
        assert page["length"] == len(expected)
        expected_next = offset + len(expected)
        assert page["next_offset"] == (expected_next if expected_next < len(text) else None)
        pages.append(page["content"])
        offset = page["next_offset"]
    assert "".join(pages) == text, "the pages must rebuild the body exactly"

    middle_start = document.text.position_of("middle") - 10
    middle = fetch(middle_start, 100)
    assert middle["content"] == text[middle_start : middle_start + 100]
    assert document.text.markers["middle"] in middle["content"]

    tail_start = len(text) - 50
    tail = fetch(tail_start, 100)
    assert tail["content"] == text[tail_start:]
    assert (tail["length"], tail["next_offset"]) == (50, None)
    observed(
        f"SIT-102 {kind}",
        {"code_points": len(text), "pages_of_100000": len(pages)},
    )
