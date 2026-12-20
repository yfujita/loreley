"""SIT-120〜SIT-128: 日本語の全文検索(kuromoji + 2-gram)を実 OpenSearch・実 api に対して確かめる結合テスト。

目的:
    Search API の単体テストはクエリの形だけを固定する。どの文書が当たるか・どの順に並ぶか・`digest` に
    何が入るかは、実 OpenSearch の kuromoji・ICU・2-gram のアナライザと、スキーマ
    (`infra/opensearch/schema/search-index.json`)で決まるので、ここで確かめる。期待値は検索結果から
    導かず、設計書の確認ケースと、文書を作ったテストの側で決める。

合成文書:
    test_80_search.py と同じく、テストごとに専用の `source_id` を作って検索インデックスのエイリアスへ
    直接書き、テストの後に消す(安全条件は support.py の冒頭)。

参照する設計書の章:
    - search-api-v0.3.md 3.2(検索の意味)・3.3a(挙動の変化と制限)・3.5(0 語)
    - search-api-architecture-v0.3.md 4 章(クエリ)・5 章(ハイライト)・13.3(確認ケース C1〜C22)
    - opensearch/schema/search-index-v0.12.md 4.1(アナライザ)・8 章(JA-1・JA-2・JA-4)

扱うシナリオ: SIT-120〜SIT-128(各テストの docstring)
"""

import unicodedata
from dataclasses import dataclass, field
from typing import Any

import pytest

from support import (
    SEARCH_INDEX,
    OpenSearchProbe,
    SearchApi,
    SyntheticDocument,
    SyntheticDocumentWriter,
    hit_ids,
    observed,
    search_body,
)

# `q` のどの語・gram も持たない文。長い本文の詰め物にする。
FILLER = "会議室の予約は前日までに行う。"


@dataclass(frozen=True)
class KeywordCase:
    """1 つの `q` と、その `q` 用の文書(名前 → 本文)。

    `recorded` は当たるかどうかを設計が定めていない文書で、結果を記録するだけにする。`first` は
    1 位になる文書の名前。
    """

    q: str
    hits: dict[str, str] = field(default_factory=dict)
    misses: dict[str, str] = field(default_factory=dict)
    recorded: dict[str, str] = field(default_factory=dict)
    first: str | None = None


# search-api-architecture-v0.3.md 13.3 の確認ケース(C1〜C21)。C17 と C22 は別のテスト。
KEYWORD_CASES = {
    "C1-word": KeywordCase(
        "東京都",
        hits={"tokyo": "東京都の施設を案内する"},
        misses={"kyoto": "京都の観光", "to-kyoto": "東京から京都へ移動する"},
    ),
    "C2-english-word": KeywordCase(
        "server",
        hits={"word": "please restart the server now"},
        misses={"grams": "a rose for her under the curve"},
    ),
    "C3-substring": KeywordCase(
        "ベルネテス",
        hits={"kubernetes": "クベルネテスの運用を始める"},
        misses={"other": "コンテナの監視を始める"},
    ),
    "C4-separated-parts": KeywordCase(
        "ベルネ 運用",
        misses={"kubernetes": "クベルネテスの運用を始める"},
    ),
    "C5-one-letter-word": KeywordCase(
        "A サーバー",
        hits={"a": "A サーバーを再起動した"},
        misses={"b": "B サーバーを再起動した"},
    ),
    "C6-hyphen": KeywordCase(
        "A-サーバー",
        hits={"hyphen": "A-サーバーを再起動した"},
        misses={"b": "B サーバーを再起動した"},
        recorded={"space": "A サーバーを再起動した"},
    ),
    "C7-symbol-term": KeywordCase(
        "C++ サーバー",
        hits={"cpp": "C++ サーバーを実装した"},
        misses={"java": "Java サーバーを実装した"},
    ),
    "C8-one-kanji-and-word": KeywordCase(
        "猫 サーバー",
        hits={"both": "猫の写真を置くサーバー"},
        misses={"server-only": "犬の写真を置くサーバー"},
    ),
    "C9-two-one-kanji": KeywordCase(
        "猫 犬",
        hits={"both": "猫と犬を飼っている"},
        misses={"cat": "猫を飼っている", "dog": "犬を飼っている"},
    ),
    "C10-model-number": KeywordCase(
        "X-100",
        hits={"exact": "型番 X-100 の仕様", "partial": "型番 ABX-1000 の仕様"},
        misses={"other": "型番 Y-100 の仕様"},
    ),
    "C11-particle": KeywordCase(
        "東京 の 観光",
        hits={"both": "観光客が東京を訪れる"},
        misses={"osaka": "観光客が大阪を訪れる"},
    ),
    "C11-slash": KeywordCase(
        "東京 / 観光",
        hits={"both": "観光客が東京を訪れる"},
        misses={"osaka": "観光客が大阪を訪れる"},
    ),
    "C12-symbols-mixed-in": KeywordCase(
        "経費 !!!",
        hits={"word": "経費を申請する締め切り", "with-symbols": "経費 !!! の締め切り"},
        misses={"symbols-only": "締め切り !!!"},
        first="with-symbols",
    ),
    "C13-separated-words": KeywordCase(
        "経費 精算",
        hits={"separated": "経費の申請は月末で、出張の後に精算する"},
        misses={"one-word": "経費の申請は月末"},
    ),
    "C14-phrase": KeywordCase(
        "経費精算手順",
        hits={"phrase": "経費精算手順を説明する"},
        misses={"other": "会議室の予約を説明する"},
    ),
    "C15-exclamations": KeywordCase(
        "!!!",
        hits={"with": "締め切りは明日です!!!"},
        misses={"without": "締め切りは明日です"},
    ),
    "C15-dashes": KeywordCase(
        "---",
        hits={"with": "区切り --- の下に書く"},
        misses={"without": "区切りの下に書く"},
    ),
    # 1 文字の助詞・記号は、その文字を含む文書があっても 0 件(どちらのアナライザでも語にならない)。
    "C16-particle": KeywordCase("の", misses={"contains": "私の部屋"}),
    "C16-symbol": KeywordCase("*", misses={"contains": "a * b を計算する"}),
    "C16-word-and-particle": KeywordCase(
        "猫 の",
        hits={"cat": "猫を飼っている"},
        misses={"particle-only": "私の部屋"},
    ),
    "C18-plus-plus": KeywordCase(
        "C++",
        hits={"cpp": "C++ の入門書", "c": "C の入門書", "csharp": "C# の入門書"},
        first="cpp",
    ),
    "C19-inflection": KeywordCase(
        "走った",
        hits={"run": "彼は毎朝走る"},
        misses={"walk": "彼は毎朝歩く"},
    ),
    "C20-halfwidth-kana": KeywordCase(
        "ｶﾞｲﾄﾞ",
        hits={"guide": "利用ガイドを読む"},
        misses={"terms": "利用規約を読む"},
    ),
    "C20-fullwidth-upper": KeywordCase(
        "ＡＢＣ",  # noqa: RUF001
        hits={"abc": "abc の仕様書"},
        misses={"abd": "abd の仕様書"},
    ),
    "mixed-japanese-english": KeywordCase(
        "ＯｐｅｎＳｅａｒｃｈ 設定",  # noqa: RUF001
        hits={"both": "opensearchの設定を変える"},
        misses={"other": "opensearchの監視を変える"},
    ),
    "C21-alpha": KeywordCase(
        "alpha",
        hits={"partial": "the alphabet song"},
        misses={"other": "the number song"},
    ),
    "C21-cat": KeywordCase(
        "cat",
        hits={"partial": "please concatenate files"},
        misses={"other": "please merge files"},
    ),
    "C21-server": KeywordCase(
        "server",
        hits={"partial": "our webserver restarted"},
        misses={"other": "our website restarted"},
    ),
    # 以下は、設計書が「未確認」「推測」とする入力で、結果を記録する(S 3.3a・3.5)。
    "record-long-vowel-mark": KeywordCase(
        "ー", recorded={"mark": "記号ー の説明", "server": "サーバーを使う"}
    ),
    "record-particle-only": KeywordCase("から", recorded={"contains": "東京から出発する"}),
    "record-auxiliary-only": KeywordCase("です", recorded={"contains": "これは本です"}),
    "record-emoji": KeywordCase(
        "\U0001f600\U0001f600", recorded={"contains": "顔 \U0001f600\U0001f600"}
    ),
    "record-version": KeywordCase(
        "v1.2", recorded={"contains": "v1.2.3 の変更点", "other": "v2.0 の変更点"}
    ),
    "record-underscore": KeywordCase("user", recorded={"contains": "user_id を指定する"}),
    "record-ticket": KeywordCase("ABC", recorded={"contains": "ABC-123 を修正した"}),
}


def document(name: str, content: str, *, title: str = "doc") -> SyntheticDocument:
    return SyntheticDocument(external_id=f"{name}.txt", title=title, content=content)


@pytest.mark.parametrize("case", KEYWORD_CASES.values(), ids=KEYWORD_CASES.keys())
def test_a_keyword_hits_the_expected_documents(
    case: KeywordCase, search_api: SearchApi, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-120。search-api-architecture-v0.3.md 13.3 の C1〜C16・C18〜C21)
    単語の一致・活用形・全角半角・大小文字・日英混在・部分一致が当たり、単語の区切りが違う文書や、
    1 文字の語・記号が違う文書には当たらないこと。

    【前提と手順】
    前提: ケースごとに専用の `source_id` を作り、当たる文書・当たらない文書・結果を記録する文書を書く。
    手順: `q` と `source_ids` で検索する。

    【期待する結果とその根拠】
    - 当たる文書がすべて当たり、当たらない文書は当たらない(記録する文書は合否に含めない)。
    - `first` を定めたケース(C12・C18)は、`q` の文字列をそのまま含む文書が 1 位。
    - `record-*` は、設計書が挙動を定めていない入力の結果を `[observed]` に出す。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch のアナライザと 3 段のクエリの当たり方。
    """
    contents = {**case.hits, **case.misses, **case.recorded}
    with synthetic_documents.owned_source("ja") as source_id:
        written = synthetic_documents.write(
            source_id, [document(name, content) for name, content in contents.items()]
        )
        names = dict(zip(written, contents, strict=True))
        body = search_body(search_api, q=case.q, source_ids=[source_id])
        ranked = [names[document_id] for document_id in hit_ids(body)]

        assert set(ranked) - set(case.recorded) == set(case.hits), (
            f"q={case.q!r}: unexpected hits: {ranked}"
        )
        if case.first is not None:
            assert ranked[0] == case.first, f"q={case.q!r}: {case.first} must rank first: {ranked}"
        if case.recorded or case.first is not None:
            observed(
                f"SIT-120 q={case.q!r} ranking",
                [(names[item["document_id"]], round(item["score"], 3)) for item in body["items"]],
            )


def test_words_split_across_fields_and_an_nfd_title_match(
    search_api: SearchApi, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-121。C17・C20 の NFD のタイトル)
    語がタイトルと本文に分かれた文書が当たること(フィールドをまたぐ AND)。NFD のタイトル(濁点が
    結合文字)が、NFC の `q` で当たること(索引の側も `nfkc_cf` で正規化する。SAPI-U-13)。

    【前提と手順】
    前提: 専用の `source_id` に 3 件。SPLIT(タイトル `経理規程`・本文に `手順`)、HALF(タイトル `経理規程`
    だけで `手順` はない)、NFD(タイトルが NFD の `ガイドライン`)。
    手順: `q=経理 手順`・`q=ガイドライン`(NFC)を送る。

    【期待する結果とその根拠】
    - `経理 手順` は SPLIT だけ(S 3.2 の (A))。`ガイドライン` は NFD だけ。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の `cross_fields` と ICU の正規化。
    """
    nfd_title = unicodedata.normalize("NFD", "ガイドライン")
    assert nfd_title != "ガイドライン"
    with synthetic_documents.owned_source("fields") as source_id:
        split, _half, nfd = synthetic_documents.write(
            source_id,
            [
                document("split", "出張の手順を示す", title="経理規程"),
                document("half", "出張の目的を示す", title="経理規程"),
                document("nfd", "本文", title=nfd_title),
            ],
        )

        def ids_of(q: str) -> list[str]:
            return hit_ids(search_body(search_api, q=q, source_ids=[source_id]))

        assert ids_of("経理 手順") == [split]
        assert ids_of("ガイドライン") == [nfd]


def matching_ids(opensearch: OpenSearchProbe, source_id: str, query: dict[str, Any]) -> set[str]:
    """検索インデックスを直接検索して、`source_id` の中で `query` に一致する文書の ID を返す。"""
    body = opensearch.search_with_body(
        SEARCH_INDEX,
        {
            "query": {"bool": {"filter": [{"term": {"source_id": source_id}}], "must": [query]}},
            "_source": False,
        },
    )
    return {hit["_id"] for hit in body["hits"]["hits"]}


def test_a_line_break_between_words_is_matched_by_words_and_not_by_the_bigram_phrase(
    search_api: SearchApi,
    opensearch: OpenSearchProbe,
    synthetic_documents: SyntheticDocumentWriter,
) -> None:
    """【何を確認するか】(SIT-127。C22)
    `東京 都庁` が、語が改行で分かれた文書には語の AND で当たること。空白のない `東京都庁` には、
    2-gram のフレーズ(空白・記号まで区別する)では当たらないこと。

    【前提と手順】
    前提: 専用の `source_id` に 2 件(改行で分かれた `東京`・`都庁`、続けて書いた `東京都庁`)。
    手順: `q=東京 都庁` で API を呼び、`content.bi` のフレーズを OpenSearch に直接送る。

    【期待する結果とその根拠】
    - 改行で分かれた文書は API で当たる(S 3.2 の (A))。
    - `content.bi` のフレーズは、どちらの文書にも当たらない(`q` 全体の連続がない。S 3.3a)。
    - `東京都庁` が語の AND で当たるかは kuromoji の区切りによるので、記録する。

    【単体テストでは確認できず実機で確認する点】
    2-gram が空白・改行も含めて作られること。
    """
    with synthetic_documents.owned_source("space") as source_id:
        newline, joined = synthetic_documents.write(
            source_id,
            [
                document("newline", "行き先は東京\n都庁の近く"),
                document("joined", "東京都庁の展望室"),
            ],
        )
        hits = set(hit_ids(search_body(search_api, q="東京 都庁", source_ids=[source_id])))

        assert newline in hits
        phrase = {"match_phrase": {"content.bi": "東京 都庁"}}
        assert matching_ids(opensearch, source_id, phrase) == set()
        observed("SIT-127 東京都庁 is a hit of q='東京 都庁' (by the words)", joined in hits)


# 3 段の順を確かめる文書の組(`q`、段 1〜3 が最上位になる本文)。段 1 の文書は 2・3 段目にも当たる。
# 長文の組は、短文の組に同じ量の詰め物を足して長さをそろえる。
PADDING = FILLER * 40
STAGE_SETS = {
    "short": (
        "東京都",
        "東京都の施設を案内する",
        "都が運営する東京の施設",
        "東京都庁の施設を案内する",
    ),
    "model-number": (
        "X-100",
        "型番 X-100 の装置",
        "100 台の X 線の装置",
        "型番 ABX-1000 の装置",
    ),
    "long": (
        "東京都",
        PADDING + "東京都の施設を案内する。" + PADDING,
        PADDING + "都が運営する東京の施設。" + PADDING,
        PADDING + "東京都庁の施設を案内する。" + PADDING,
    ),
}


@pytest.mark.parametrize(("q", "first", "second", "third"), STAGE_SETS.values(), ids=STAGE_SETS)
def test_documents_are_ranked_by_the_three_stages(
    q: str,
    first: str,
    second: str,
    third: str,
    search_api: SearchApi,
    opensearch: OpenSearchProbe,
    synthetic_documents: SyntheticDocumentWriter,
) -> None:
    """【何を確認するか】(SIT-122。search-api-architecture-v0.3.md 13.3 の「3 段の順」)
    条件をそろえた文書が、1. kuromoji のフレーズ > 2. kuromoji の AND > 3. 2-gram のフレーズの順に
    並ぶこと(単語として一致する文書は、2-gram だけで一致する文書より上位)。

    【前提と手順】
    前提: 専用の `source_id` に、最上位の段が 1・2・3 の文書を 1 件ずつ(タイトルは同じ、本文の長さは同程度)。
    組は短文・型番・長文。
    手順: 先に、段ごとのクエリを OpenSearch に直接送って、各文書の最上位の段が意図どおりであることを
    確かめる。次に `q` で API を呼ぶ。

    【期待する結果とその根拠】
    - kuromoji のフレーズは 1 件目だけ、kuromoji の AND は 1・2 件目、2-gram のフレーズは 1・3 件目。
    - API の並びは 1・2・3 件目の順(SC 4.4。順はソフトな優先順位なので、長さ・語の頻度をそろえた文書で)。

    【単体テストでは確認できず実機で確認する点】
    boost(8・4・2)の加算が、実際の BM25 のスコアでこの順になること。
    """
    with synthetic_documents.owned_source("stage") as source_id:
        phrase_id, words_id, bigram_id = synthetic_documents.write(
            source_id,
            [document("s1", first), document("s2", second), document("s3", third)],
        )
        kuromoji_phrase = {"match_phrase": {"content.kuromoji": q}}
        kuromoji_and = {"match": {"content.kuromoji": {"query": q, "operator": "and"}}}
        bigram_phrase = {"match_phrase": {"content.bi": q}}
        assert matching_ids(opensearch, source_id, kuromoji_phrase) == {phrase_id}
        assert matching_ids(opensearch, source_id, kuromoji_and) == {phrase_id, words_id}
        assert matching_ids(opensearch, source_id, bigram_phrase) == {phrase_id, bigram_id}

        body = search_body(search_api, q=q, source_ids=[source_id])

        observed(f"SIT-122 q={q!r} scores", [round(item["score"], 3) for item in body["items"]])
        assert hit_ids(body) == [phrase_id, words_id, bigram_id], f"stage order: {body['items']}"


def test_the_kuromoji_phrase_alone_ranks_a_document_higher(
    search_api: SearchApi,
    opensearch: OpenSearchProbe,
    synthetic_documents: SyntheticDocumentWriter,
) -> None:
    """【何を確認するか】(SIT-128。段 1 の単独の効き)
    kuromoji のフレーズ(段 1。boost 8)だけの差で、順位とスコアが決まること。SIT-122 の文書は、
    最上位が段 1 の文書が段 2・3 にも当たるので、段 1 を外しても順が変わらない。この組は、2 つの文書とも
    段 2 に当たり、段 3 には当たらないので、差は段 1 だけになる。

    【前提と手順】
    前提: 専用の `source_id` に 2 件。ADJACENT(`経費` と `精算` が隣り合う)、SEPARATED(離れている。
    ADJACENT より短い本文。長さによる BM25 の差は、SEPARATED に有利になる向き)。`q=経費 精算`(空白を
    含む。2-gram のフレーズは空白まで連続を求めるので、どちらにも当たらない)。
    手順: 先に直接クエリで、`content.kuromoji` のフレーズは ADJACENT だけ、AND は両方、`content.bi` の
    フレーズは 0 件であることを確かめる。次に API を呼ぶ。

    【期待する結果とその根拠】
    - API の並びは [ADJACENT, SEPARATED] で、ADJACENT の `score` が大きい(段 1 の加点。SC 4.4)。

    【単体テストでは確認できず実機で確認する点】
    外側の `should`(段 1)が、実際にスコアと順位に効くこと。
    """
    q = "経費 精算"
    with synthetic_documents.owned_source("stage1") as source_id:
        adjacent, separated = synthetic_documents.write(
            source_id,
            [
                document("adjacent", "経費精算の手順を説明する資料"),
                document("separated", "経費を出して精算する"),
            ],
        )
        kuromoji_phrase = {"match_phrase": {"content.kuromoji": q}}
        kuromoji_and = {"match": {"content.kuromoji": {"query": q, "operator": "and"}}}
        bigram_phrase = {"match_phrase": {"content.bi": q}}
        assert matching_ids(opensearch, source_id, kuromoji_phrase) == {adjacent}
        assert matching_ids(opensearch, source_id, kuromoji_and) == {adjacent, separated}
        assert matching_ids(opensearch, source_id, bigram_phrase) == set()

        body = search_body(search_api, q=q, source_ids=[source_id])

        scores = {item["document_id"]: item["score"] for item in body["items"]}
        observed("SIT-128 scores (adjacent, separated)", [scores[adjacent], scores[separated]])
        assert hit_ids(body) == [adjacent, separated], f"stage 1 must decide: {body['items']}"
        assert scores[adjacent] > scores[separated]


def test_a_compound_word_phrase_hits_by_the_kuromoji_phrase(
    search_api: SearchApi,
    opensearch: OpenSearchProbe,
    synthetic_documents: SyntheticDocumentWriter,
) -> None:
    """【何を確認するか】(SIT-126。search-index-v0.12.md 8 章 JA-1)
    複合語を含むフレーズが、kuromoji のフレーズ(段 1)で当たること(`discard_compound_token: true`)。

    【前提と手順】
    前提: 専用の `source_id` に 1 件(`私は関西国際空港を利用した`)。
    手順: `q=は関西国際空港を利用` で API を呼び、`content.kuromoji` のフレーズを OpenSearch に直接送る。

    【期待する結果とその根拠】
    - どちらも、この文書に当たる。

    【単体テストでは確認できず実機で確認する点】
    kuromoji の `search` モードの分割語の位置。
    """
    q = "は関西国際空港を利用"
    with synthetic_documents.owned_source("compound") as source_id:
        (document_id,) = synthetic_documents.write(
            source_id, [document("airport", "私は関西国際空港を利用した")]
        )

        assert hit_ids(search_body(search_api, q=q, source_ids=[source_id])) == [document_id]
        phrase = {"match_phrase": {"content.kuromoji": q}}
        assert matching_ids(opensearch, source_id, phrase) == {document_id}


def test_a_hit_of_the_bigram_only_gives_a_digest_around_the_hit(
    search_api: SearchApi,
    opensearch: OpenSearchProbe,
    synthetic_documents: SyntheticDocumentWriter,
) -> None:
    """【何を確認するか】(SIT-123。search-api-architecture-v0.3.md 13.3 の「部分一致と `digest`」)
    `content.bi` だけで当たった文書の `digest` が、本文の後ろのほうの当たりを含む断片になること。
    タイトルだけで当たった文書の `digest` は本文の先頭になること。

    【前提と手順】
    前提: 専用の `source_id` に 2 件。BODY(詰め物の文の後ろに `クベルネテス`)、TITLE(タイトルだけに
    `クベルネテス`)。
    手順: `content.kuromoji` では当たらないことを直接確かめてから、`q=ベルネテス` で API を呼ぶ。

    【期待する結果とその根拠】
    - 2 件とも当たる。BODY の `digest` は、どの断片も `ベルネテス` を含み、本文の先頭ではない
      (SAPI-P-50 (a))。TITLE の `digest` は本文の先頭(同 (i))。

    【単体テストでは確認できず実機で確認する点】
    `matched_fields` と `highlight_query` で、2-gram の当たりが断片と目印になること。
    """
    q = "ベルネテス"
    body_content = FILLER * 60 + "新しい基盤はクベルネテスで動かす。" + FILLER * 10
    title_content = FILLER * 60
    with synthetic_documents.owned_source("partial") as source_id:
        body_id, title_id = synthetic_documents.write(
            source_id,
            [
                document("body", body_content),
                document("title", title_content, title="クベルネテス入門"),
            ],
        )
        words = {"match": {"content.kuromoji": {"query": q, "operator": "and"}}}
        assert matching_ids(opensearch, source_id, words) == set()

        body = search_body(search_api, q=q, source_ids=[source_id])

        digests = {item["document_id"]: item["digest"] for item in body["items"]}
        assert set(digests) == {body_id, title_id}
        assert digests[body_id] and all(q in fragment for fragment in digests[body_id]), (
            f"the digest must contain the hit: {digests[body_id]}"
        )
        assert all(fragment in body_content for fragment in digests[body_id])
        assert digests[title_id] and title_content.startswith(digests[title_id][0])


def test_digest_keeps_the_original_notation_of_the_body(
    search_api: SearchApi,
    opensearch: OpenSearchProbe,
    synthetic_documents: SyntheticDocumentWriter,
) -> None:
    """【何を確認するか】(SIT-124。search-api-architecture-v0.3.md 13.3 の「ハイライトの原文」)
    半角カナ・全角英数の本文に、表記を変えた `q` で当たり、`digest` が本文の原文の表記のままであること。
    ICU 正規化で展開される文字(`㍿`)を含む本文の `digest` が壊れないこと。

    【前提と手順】
    前提: 専用の `source_id` に 2 件。どちらも詰め物の文の後ろに当たりを置く。
    手順: `q=ガイドライン`・`q=abc123`・`q=株式会社` を送る。空白・記号を含む `q` の強調の見え方は、
    同じ形のハイライトを OpenSearch に直接送って記録する。

    【期待する結果とその根拠】
    - `digest` の各断片は本文の連続した部分文字列(正規化されず、目印が残らない)で、原文の表記の当たりを
      含む(SC 5.1・5.4)。

    【単体テストでは確認できず実機で確認する点】
    ICU 正規化をまたぐオフセットで、unified ハイライタが原文の位置に目印を付けること(SAA-U-16)。
    """
    width_content = FILLER * 30 + "ｶﾞｲﾄﾞﾗｲﾝと型番ＡＢＣ１２３の説明を置く。"
    company_content = FILLER * 30 + "当社は㍿サンプルの製品を扱う。"
    with synthetic_documents.owned_source("notation") as source_id:
        width_id, company_id = synthetic_documents.write(
            source_id, [document("width", width_content), document("company", company_content)]
        )
        for q, document_id, content, original in (
            ("ガイドライン", width_id, width_content, "ｶﾞｲﾄﾞﾗｲﾝ"),
            ("abc123", width_id, width_content, "ＡＢＣ１２３"),  # noqa: RUF001
            ("株式会社", company_id, company_content, "㍿"),
        ):
            (item,) = search_body(search_api, q=q, source_ids=[source_id])["items"]
            assert item["document_id"] == document_id
            assert all(fragment in content for fragment in item["digest"]), (
                f"q={q!r}: a fragment must be the original text: {item['digest']}"
            )
            assert any(original in fragment for fragment in item["digest"]), (
                f"q={q!r}: the digest must contain {original!r}: {item['digest']}"
            )
            observed(f"SIT-124 q={q!r} digest", item["digest"])

        synthetic_documents.write(
            source_id, [document("symbols", "A サーバーと C++ サーバーを管理する。")]
        )
        for q in ("A サーバー", "C++ サーバー"):
            body = opensearch.search_with_body(
                SEARCH_INDEX,
                {
                    "query": {"term": {"source_id": source_id}},
                    "_source": False,
                    "highlight": {
                        "type": "unified",
                        "fields": {"content.kuromoji": {"matched_fields": ["content.bi"]}},
                        "highlight_query": {
                            "bool": {
                                "should": [
                                    {"match": {"content.kuromoji": {"query": q}}},
                                    {"match_phrase": {"content.bi": {"query": q}}},
                                ]
                            }
                        },
                    },
                },
            )
            observed(
                f"SIT-124 q={q!r} highlighted terms",
                [hit["highlight"] for hit in body["hits"]["hits"] if "highlight" in hit],
            )


# Schema v0.12 4.1 の「解析の実測」(kuromoji 側)と「2-gram 側の期待」: (入力, kuromoji, 2-gram)。
ANALYSIS_CASES = [
    ("猫", ["猫"], []),
    ("A サーバー", ["a", "サーバ"], ["a ", " サ", "サー", "ーバ", "バー"]),
    ("C++", ["c"], ["c+", "++"]),
    ("C#", ["c"], ["c#"]),
    ("の", [], []),
    ("*", [], []),
    ("!!!", [], ["!!", "!!"]),
    ("東京都", ["東京", "都"], ["東京", "京都"]),
    ("㍿", ["株式", "会社"], ["株式", "式会", "会社"]),
    ("走った", ["走る"], ["走っ", "った"]),
    ("\U0001f600", [], []),
]


def test_the_analyzers_of_the_index_split_texts_as_designed(opensearch: OpenSearchProbe) -> None:
    """【何を確認するか】(SIT-125。search-index-v0.12.md 8 章 JA-2・JA-4)
    検索インデックスの `.kuromoji`・`.bi` のアナライザが、設計書の表のとおりに語・gram を作ること。

    【前提と手順】
    手順: 検索インデックスのエイリアスに、フィールドを指定した `_analyze` を送る。

    【期待する結果とその根拠】
    - `ANALYSIS_CASES` のとおり(Schema v0.12 4.1)。2-gram は空白・記号を含み、1 文字は gram を作らない。
    - 半角カナ・全角英数は、`nfkc_cf` で正規化した後の文字列の解析結果と同じ。
    - `analysis-kuromoji`・`analysis-icu` が、OpenSearch 本体と同じ版で入っている(JA-4)。
    - 記号・区切りを含む英語の語(Schema v0.12 の U-10 (a))と、助詞だけの入力は、結果を記録する。

    【単体テストでは確認できず実機で確認する点】
    プラグインのアナライザの実際の出力。
    """

    def tokens(field_name: str, text: str) -> list[str]:
        return opensearch.analyze(SEARCH_INDEX, field_name, text)

    for text, kuromoji, bigram in ANALYSIS_CASES:
        assert tokens("content.kuromoji", text) == kuromoji, f"kuromoji of {text!r}"
        assert tokens("content.bi", text) == bigram, f"bigram of {text!r}"
    # JA-4: プラグインが入っていて、本体と同じ版であること。
    plugins = opensearch.plugin_versions()
    for plugin in ("analysis-kuromoji", "analysis-icu"):
        assert plugins.get(plugin) == opensearch.version(), (
            f"{plugin} must match the OpenSearch: {plugins}"
        )
    for original, normalized in (("ｶﾞｲﾄﾞ", "ガイド"), ("ＡＢＣ", "abc")):  # noqa: RUF001
        for field_name in ("content.kuromoji", "content.bi"):
            assert tokens(field_name, original) == tokens(field_name, normalized), (
                f"{field_name} of {original!r} must equal that of {normalized!r}"
            )
    observed(
        "SIT-125 recorded analysis (kuromoji, bigram)",
        {
            text: (tokens("content.kuromoji", text), tokens("content.bi", text))
            for text in ("v1.2.3", "user_id", "ABC-123", "X-100", "から", "です", "ー")
        },
    )
