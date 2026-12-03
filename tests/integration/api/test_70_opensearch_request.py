"""AIT-70〜AIT-79: OpenSearch へのリクエスト送信(EP-15 `POST /opensearch/request`)。

目的:
    O1 の「リクエスト送信」タブが呼ぶ EP-15 が、実 OpenSearch に対して、GET・HEAD だけを中継し、
    OpenSearch の応答(4xx・5xx を含む)を `status`・`content_type`・`body`・`truncated` に写すことを
    確かめる。単体テストでは、OpenSearch は fake・ローカルのスタブで、次を確認できない。
      - 実 OpenSearch が返す `Content-Type`(JSON と `_cat` のテキスト)・HEAD の応答・4xx の本文
      - 本文つきの GET を、実 OpenSearch が受け付けて検索として実行すること(urllib3 の送信が
        opensearch-py を通らない別経路であることの実機確認)
      - NDJSON(`_msearch`)を `Content-Type: application/json` で送ったときの、実 OpenSearch の挙動
        (AAPI-U-13)
      - GET・HEAD 以外が、送り先の OpenSearch に届かないこと(索引の有無で確かめる)
      - 実 OpenSearch の応答が 1 MiB を超えたときの切り詰め
      - 副作用のある GET(`/_flush`・`/_refresh`・`?scroll=`。P1・AAPI-U-14)が拒否されずに実行されること
    入力検証の全パターン・通信の失敗(503)の全分岐・パスの再検査は単体テストに任せ、ここでは再検証しない。

参照する設計書の章:
    - admin-api-v0.3.md 7.2(EP-15。前提 P1)、2.12(検証の順序)
    - admin-api-architecture-v0.3.md 2.3 (6)(読み取り専用の保証)、3.8(中継の層)、12.4(AAA-U-11〜15)

扱うシナリオ: AIT-70(JSON の GET)、AIT-71(HEAD)、AIT-72(`_cat` のテキストと OpenSearch の 4xx)、
AIT-73(本文つきの GET)、AIT-74(NDJSON)、AIT-75(GET・HEAD 以外が届かない)、AIT-76(入口の検証)、
AIT-77(1 MiB の切り詰め)、AIT-78(副作用のある GET と読める範囲)、AIT-79(日本語の往復)

データについて:
    EP-15 は OpenSearch を**読むだけ**で、他のシナリオのデータ(ソース・ジョブ・文書)を変えない。
    他のシナリオに合わせて待つ必要はなく、前提のデータも要らない(索引が空でも成り立つ内容にしてある)。
    AIT-75 だけは、送り先に届かなかったことを確かめるため、存在しない索引名(一意)の有無を直接読む。
    ただし AIT-78 は、副作用のある GET(`/_flush`・`/_refresh`・`?scroll=1m`)を実際に送るので、flush・refresh
    の回数が増え、スクロールのコンテキストが残る(OpenSearch が保持期限の 1 分で消す)。データは変わらない。
"""

import json
from typing import Any

import pytest

from support import (
    JOBS_INDEX,
    SOURCES_INDEX,
    AdminApi,
    OpenSearchProbe,
    expect_error,
    expect_json,
    observed,
    unique_id,
)

# EP-15 の応答本文の上限(1 MiB。admin-api 7.2)。
RESPONSE_MAX_BYTES = 1024 * 1024
JSON_CONTENT_TYPE_PREFIX = "application/json"
TEXT_CONTENT_TYPE_PREFIX = "text/plain"


def relay(api: AdminApi, method: str, path: str, body: str | None = None) -> dict[str, Any]:
    """EP-15 を呼び、200 の応答本文(`status`・`content_type`・`body`・`truncated`)を返す。"""
    request: dict[str, Any] = {"method": method, "path": path}
    if body is not None:
        request["body"] = body
    relayed = expect_json(api.opensearch_request(request), 200)
    assert set(relayed) == {"status", "content_type", "body", "truncated"}, (
        f"EP-15 must return exactly the 4 keys: {relayed}"
    )
    return dict(relayed)


def parse_json_body(relayed: dict[str, Any]) -> Any:
    """`body`(JSON の文字列)を読む。OpenSearch の応答が JSON であることの確認を兼ねる。"""
    assert relayed["content_type"] is not None
    assert relayed["content_type"].startswith(JSON_CONTENT_TYPE_PREFIX), (
        f"content_type must be JSON: {relayed['content_type']}"
    )
    return json.loads(relayed["body"])


def test_get_root_and_cluster_health_return_json_with_opensearch_status(api: AdminApi) -> None:
    """【何を確認するか】(AIT-70)
    `GET /` と `GET /_cluster/health` が、OpenSearch の 200 を `status` に、JSON の文字列を `body` に
    入れて返すこと。

    【前提と手順】
    前提: compose で起動済み。手順: EP-15 に `GET /`、`GET /_cluster/health` を渡す。

    【期待する結果とその根拠】
    - EP-15 自体は 200。`status=200`、`content_type` は `application/json` で始まり、`truncated=false`。
    - `body` は JSON として読め、`/` は `version.distribution=opensearch`、`/_cluster/health` は
      `status` が green・yellow・red のどれか(admin-api 7.2 の応答)。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch が返す本文・`Content-Type` が、`body`・`content_type` にそのまま入ること。
    """
    root = relay(api, "GET", "/")
    health = relay(api, "GET", "/_cluster/health")

    for relayed in (root, health):
        assert relayed["status"] == 200, f"OpenSearch must answer 200: {relayed}"
        assert relayed["truncated"] is False, f"a small response must not be truncated: {relayed}"
    assert parse_json_body(root)["version"]["distribution"] == "opensearch", (
        f"GET / must return the OpenSearch banner: {root['body'][:300]}"
    )
    assert parse_json_body(health)["status"] in {"green", "yellow", "red"}, (
        f"GET /_cluster/health must return the cluster status: {health['body'][:300]}"
    )


def test_head_returns_the_status_with_an_empty_body(api: AdminApi) -> None:
    """【何を確認するか】(AIT-71)
    `HEAD /{存在する索引}` が `status=200`、存在しない索引が `status=404` で、どちらも `body` が空で、
    EP-15 自体は 200 であること。

    【前提と手順】
    前提: `loreley-jobs` がある(`opensearch-init` が作る)。手順: EP-15 に `HEAD /loreley-jobs`、
    `HEAD /{存在しない一意な索引名}` を渡す。

    【期待する結果とその根拠】
    - どちらも EP-15 は 200、`body=""`、`truncated=false`(HEAD は本文なし。admin-api 7.2)。
    - 存在する索引は `status=200`、存在しない索引は `status=404`(OpenSearch の 4xx は 200 の `status`
      に入る)。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の HEAD の応答(本文なし・`Content-Length` あり)を読まずに接続を閉じても、続く
    要求が壊れないこと(HEAD の後に GET を続けて確認する)。
    """
    existing = relay(api, "HEAD", f"/{JOBS_INDEX}")
    missing = relay(api, "HEAD", f"/{unique_id('missing-index')}")
    after_head = relay(api, "GET", "/")

    assert (existing["status"], existing["body"], existing["truncated"]) == (200, "", False), (
        f"HEAD on an existing index must be status=200 with an empty body: {existing}"
    )
    assert (missing["status"], missing["body"], missing["truncated"]) == (404, "", False), (
        f"HEAD on a missing index must be status=404 with an empty body: {missing}"
    )
    assert after_head["status"] == 200, f"a request after HEAD must still work: {after_head}"


def test_cat_returns_plain_text_and_opensearch_errors_are_passed_through(api: AdminApi) -> None:
    """【何を確認するか】(AIT-72)
    `GET /_cat/indices?v` がテキスト(JSON ではない)で返ること。存在しないパスの 404 と、不正な検索本文の
    400 が、503 にならず `status` に入ること。

    【前提と手順】
    手順: EP-15 に `GET /_cat/indices?v`、`GET /{存在しない一意なパス}`、`GET /loreley-jobs/_search`
    (本文は存在しないクエリ種別 `bogus`)を渡す。

    【期待する結果とその根拠】
    - `_cat/indices?v`: `status=200`、`content_type` が `text/plain` で始まる。`body` は JSON として読めず、
      見出し行(`health status index ...`)と、`loreley-jobs` の行を含む。クエリ文字列(`?v`)が
      送り先に届いている(`v` がなければ見出し行は付かない)。
    - 存在しないパス: EP-15 は 200、`status=404`、`body` は OpenSearch のエラー(JSON)。
    - 不正な検索本文: EP-15 は 200、`status=400`、`body` の `error.type` は `parsing_exception`
      (本文が OpenSearch に届き、4xx が失敗にならずに写る。admin-api 7.2)。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の `_cat` が `text/plain` で返ること、4xx の本文がそのまま `body` に入ること。
    """
    cat = relay(api, "GET", "/_cat/indices?v")
    unknown_path = relay(api, "GET", f"/{unique_id('missing-path')}")
    bad_query = relay(api, "GET", f"/{JOBS_INDEX}/_search", '{"query": {"bogus": {}}}')

    assert cat["status"] == 200, f"_cat/indices must answer 200: {cat}"
    assert cat["content_type"] is not None and cat["content_type"].startswith(
        TEXT_CONTENT_TYPE_PREFIX
    ), f"_cat must be text/plain: {cat['content_type']}"
    with pytest.raises(json.JSONDecodeError):
        json.loads(cat["body"])
    assert cat["body"].startswith("health status index"), (
        f"?v must add the header line: {cat['body'][:200]}"
    )
    assert JOBS_INDEX in cat["body"], f"the listing must contain {JOBS_INDEX}: {cat['body'][:500]}"

    assert unknown_path["status"] == 404, f"an unknown path must be 404: {unknown_path}"
    assert parse_json_body(unknown_path)["status"] == 404

    assert bad_query["status"] == 400, f"an invalid query must be 400: {bad_query}"
    assert parse_json_body(bad_query)["error"]["type"] == "parsing_exception", (
        f"the body must reach OpenSearch: {bad_query['body'][:300]}"
    )


def test_get_search_with_a_body_returns_the_same_aggregation_as_a_direct_search(
    api: AdminApi, opensearch: OpenSearchProbe
) -> None:
    """【何を確認するか】(AIT-73)
    本文つきの `GET /{索引}/_search` が、本文のとおりに検索として実行され、OpenSearch を直接読んだ結果と
    一致すること。

    【前提と手順】
    前提: `loreley-sources` がある。手順: 件数(`track_total_hits`)と `_index` の `terms` 集計だけを求める
    本文(`size=0`)を、まずテストが OpenSearch に直接 POST して読み(期待値)、次に EP-15 の
    `GET /loreley-sources/_search` で送る。

    【期待する結果とその根拠】
    - `status=200`。`body` の `aggregations`(本文に書いたときだけ現れる)と `hits.total` が、直接読んだ
      結果と等しい(`took` などの揺れる値は比べない)。

    【単体テストでは確認できず実機で確認する点】
    GET に付けた本文(`Content-Type: application/json`)を、実 OpenSearch が検索の本文として読むこと
    (本文が捨てられると、`aggregations` が現れず、`hits` も全件の既定になる)。
    """
    search_body = {
        "size": 0,
        "track_total_hits": True,
        "aggs": {"by_index": {"terms": {"field": "_index"}}},
    }

    expected = opensearch.search_with_body(SOURCES_INDEX, search_body)
    relayed = relay(api, "GET", f"/{SOURCES_INDEX}/_search", json.dumps(search_body))

    assert relayed["status"] == 200, f"the search must succeed: {relayed}"
    actual = parse_json_body(relayed)
    assert "aggregations" in actual, f"the request body must be applied: {relayed['body'][:300]}"
    assert actual["aggregations"] == expected["aggregations"], (
        f"the aggregation must equal the direct search: {actual['aggregations']} "
        f"!= {expected['aggregations']}"
    )
    assert actual["hits"]["total"] == expected["hits"]["total"], (
        f"hits.total must equal the direct search: {actual['hits']} != {expected['hits']}"
    )


def test_get_msearch_accepts_ndjson_sent_as_application_json(api: AdminApi) -> None:
    """【何を確認するか】(AIT-74。AAPI-U-13 の実機確認)
    NDJSON の本文を、`GET /_msearch` で、`Content-Type: application/json`(EP-15 が固定で付ける)のまま
    送ると、実 OpenSearch が受け付けて実行すること。末尾の改行がないと 400 になること。

    【前提と手順】
    手順: 2 つの検索(`loreley-jobs`・`loreley-sources`。どちらも `size=0`)を 1 行ずつ並べた NDJSON
    (末尾に改行あり)を、EP-15 の `GET /_msearch` で送る。同じ NDJSON の末尾の改行を除いて、もう一度送る。

    【期待する結果とその根拠】
    - 改行あり: `status=200`、`body` の `responses` は 2 件で、どちらも `status=200`(AAPI-U-13: EP-15 は
      `Content-Type` を `application/json` に固定するが、OpenSearch は `_msearch` を受け付ける)。
    - 改行なし: `status=400`、`error.reason` が「改行で終わる必要がある」旨(OpenSearch の要件。EP-15 は
      本文を変えないので、末尾の改行は利用者が付ける)。

    【単体テストでは確認できず実機で確認する点】
    OpenSearch が `_msearch` の `Content-Type` を厳密に検査するかは、版で変わりうる。この結果は、
    `OPENSEARCH_VERSION`(compose の既定)の実機の観測であり、版を上げたときの回帰の検知を兼ねる。
    """
    ndjson = "".join(
        [
            json.dumps({"index": JOBS_INDEX}) + "\n",
            json.dumps({"query": {"match_all": {}}, "size": 0}) + "\n",
            json.dumps({"index": SOURCES_INDEX}) + "\n",
            json.dumps({"query": {"match_all": {}}, "size": 0}) + "\n",
        ]
    )

    accepted = relay(api, "GET", "/_msearch", ndjson)
    without_final_newline = relay(api, "GET", "/_msearch", ndjson.rstrip("\n"))

    assert accepted["status"] == 200, f"NDJSON as application/json must be accepted: {accepted}"
    responses = parse_json_body(accepted)["responses"]
    assert [response["status"] for response in responses] == [200, 200], (
        f"both searches must run: {accepted['body'][:500]}"
    )
    assert without_final_newline["status"] == 400, (
        f"an NDJSON without the final newline must be rejected by OpenSearch: "
        f"{without_final_newline}"
    )
    final_newline_reason = parse_json_body(without_final_newline)["error"]["reason"]
    observed("AIT-74 OpenSearch error.reason without the final newline", final_newline_reason)
    assert "newline" in final_newline_reason, (
        f"the reason must mention the newline: {without_final_newline['body'][:300]}"
    )


def test_methods_other_than_get_and_head_are_rejected_and_never_reach_opensearch(
    api: AdminApi, opensearch: OpenSearchProbe
) -> None:
    """【何を確認するか】(AIT-75)
    `POST`・`PUT`・`DELETE`・小文字の `get` が、400 `invalid_request`(`details.errors` は
    `field=method`・`reason=unsupported`)で拒否され、送り先の OpenSearch に届かないこと。

    【前提と手順】
    前提: `loreley-sources` がある。手順(それぞれ EP-15 に渡す):
      1. `POST /{存在しない一意な索引}/_doc`(本文 `{"a": 1}`)。届けば索引が自動作成される
      2. `PUT /{存在しない一意な索引}`。届けば索引が作られる
      3. `DELETE /loreley-sources`。届けば索引が消える
      4. `get /`(小文字)
    最後に、直接 OpenSearch を読んで、1・2 の索引がなく、`loreley-sources` が残ることを確かめる。

    【期待する結果とその根拠】
    - すべて 400 `invalid_request`、`retryable=false`、`details.errors == [{field: method, reason: unsupported}]`
      (大文字小文字を区別する。admin-api 7.2)。
    - 1・2 の索引は作られず、`loreley-sources` は残る(読み取り専用の保証。AAPI-K-1・C 2.3 (6))。

    【注意】
    - POST の未到達の検出は、OpenSearch の `auto_create_index` が有効(3.9.0 の既定)であることに依存する
      (無効だと、届いても索引が作られず、見逃す)。PUT の確認は、この設定に依存しない。
    - DELETE は実在の `loreley-sources` に向けるため、拒否が回帰して届くと索引が消え、以降のテストが連鎖して
      落ちうる(使い捨ての索引に向けない構造は、今回は変えない)。

    【単体テストでは確認できず実機で確認する点】
    単体テストの fake は、送り先に届かなかったことを実際の索引の有無では確認できない。
    """
    created_candidate_by_post = unique_id("must-not-exist-post")
    created_candidate_by_put = unique_id("must-not-exist-put")
    rejected_requests = [
        {"method": "POST", "path": f"/{created_candidate_by_post}/_doc", "body": '{"a": 1}'},
        {"method": "PUT", "path": f"/{created_candidate_by_put}"},
        {"method": "DELETE", "path": f"/{SOURCES_INDEX}"},
        {"method": "get", "path": "/"},
    ]

    for request in rejected_requests:
        error = expect_error(
            api.opensearch_request(request), 400, "invalid_request", expected_retryable=False
        )
        assert error["details"] == {"errors": [{"field": "method", "reason": "unsupported"}]}, (
            f"{request['method']}: the violation must be method/unsupported: {error}"
        )

    assert not opensearch.index_exists(created_candidate_by_post), (
        "POST must not reach OpenSearch (the index would have been auto-created)"
    )
    assert not opensearch.index_exists(created_candidate_by_put), (
        "PUT must not reach OpenSearch (the index would have been created)"
    )
    assert opensearch.index_exists(SOURCES_INDEX), "DELETE must not reach OpenSearch"


@pytest.mark.parametrize(
    ("request_body", "expected_field", "expected_reason"),
    [
        pytest.param(
            {"method": "GET", "path": "//evil.example/_cluster/health"},
            "path",
            "format",
            id="double-slash-host",
        ),
        pytest.param(
            {"method": "GET", "path": "@evil.example/_cluster/health"},
            "path",
            "format",
            id="at-host-without-leading-slash",
        ),
        pytest.param(
            {"method": "GET", "path": "/_cluster/health\nX-Injected: 1"},
            "path",
            "format",
            id="control-character-newline",
        ),
        pytest.param(
            {"method": "GET", "path": "/_cluster/health\x7f"},
            "path",
            "format",
            id="control-character-delete",
        ),
        pytest.param(
            {"method": "HEAD", "path": f"/{JOBS_INDEX}", "body": "{}"},
            "body",
            "exclusive",
            id="head-with-body",
        ),
    ],
)
def test_invalid_path_and_head_with_body_are_rejected_by_the_entrance_check(
    api: AdminApi, request_body: dict[str, Any], expected_field: str, expected_reason: str
) -> None:
    """【何を確認するか】(AIT-76)
    送り先を差し替えられるパス(`//host/...`・`@host/...`・制御文字)と、HEAD に本文を付けた要求が、
    400 `invalid_request`(`format`・`exclusive`)で拒否されること。

    【前提と手順】
    手順: 上のパラメータの要求を EP-15 に渡す(5 件)。

    【期待する結果とその根拠】
    - 400 `invalid_request`、`retryable=false`、`details.errors` は期待の `field`・`reason` の 1 件
      (admin-api 7.2。パスは `/` で始まり、`//` で始まらず、制御文字を含まない。HEAD の空でない本文は
      `exclusive`)。

    【単体テストでは確認できず実機で確認する点】
    実際の api(実イメージ・実際の JSON パース)で、`\\n`・`\\x7f` の制御文字が JSON の文字列として届き、
    入口の検証が `format` にすること。OpenSearch への送信は起きない(拒否される)ので、送り先の差し替えは
    実機で成立しない。
    """
    error = expect_error(
        api.opensearch_request(request_body), 400, "invalid_request", expected_retryable=False
    )

    assert error["details"] == {"errors": [{"field": expected_field, "reason": expected_reason}]}, (
        f"the violation must be {expected_field}/{expected_reason}: {error}"
    )


def test_response_over_one_mebibyte_is_truncated_to_the_first_mebibyte(api: AdminApi) -> None:
    """【何を確認するか】(AIT-77)
    OpenSearch の応答が 1 MiB を超えたとき、`truncated=true` で、`body` が先頭の 1 MiB
    (1,048,576 バイト)になること。

    【前提と手順】
    前提: 本文を持たない読み取りだけで 1 MiB を超える応答を作る手段が、実 OpenSearch の標準の API には
    ない(`_nodes`・`_mapping`・`_stats` などは、結合テストのスタックでは 100 KiB 未満)。そこで、副作用も
    索引の変更もない `GET /_analyze` に、`keyword` トークナイザ・フィルタ 4 つ・`explain=true` と、30 万文字の
    ASCII の文字列を渡す。応答は、段ごとにトークン(30 万文字)を繰り返すので約 1.5 MB になる(要求は
    EP-15 の上限 1 MiB に収まる)。

    【期待する結果とその根拠】
    - EP-15 は 200、`status=200`、`truncated=true`、`body` の長さが 1,048,576 文字(ASCII だけなので、
      文字数とバイト数が等しい)。
    - 切り詰めた `body` は JSON として閉じていない(読めない。admin-api 7.2)が、先頭は JSON の構造のまま
      (`{"detail":` で始まる。`explain=true` の応答の最上位のキーが `detail`。結果の取り違えや、本文の
      先頭を落とす不具合の検知)。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の応答に対し、上限を 1 バイト超えた分まで読んで超過を判定し、先頭 1 MiB で切ること
    (単体テストはスタブの応答で確認している)。
    """
    analyze_body = json.dumps(
        {
            "tokenizer": "keyword",
            "filter": ["lowercase", "uppercase", "lowercase", "uppercase"],
            "text": "x" * 300_000,
            "explain": True,
        }
    )

    relayed = relay(api, "GET", "/_analyze", analyze_body)

    assert relayed["status"] == 200, f"_analyze must succeed: {relayed['body'][:300]}"
    assert relayed["truncated"] is True, "a response over 1 MiB must be flagged as truncated"
    assert len(relayed["body"].encode("utf-8")) == RESPONSE_MAX_BYTES, (
        f"the body must be cut at exactly 1 MiB: {len(relayed['body'])}"
    )
    assert relayed["body"].startswith('{"detail":'), (
        f"the body must be the head of the response: {relayed['body'][:100]}"
    )
    with pytest.raises(json.JSONDecodeError):
        json.loads(relayed["body"])


def test_side_effect_gets_are_executed_and_cluster_information_is_readable(
    api: AdminApi, opensearch: OpenSearchProbe
) -> None:
    """【何を確認するか】(AIT-78。P1・AAPI-U-14 の実機確認)
    データを変えない副作用のある GET(`/_flush`・`/_refresh`・`/{索引}/_refresh`・`?scroll=`)が拒否されず
    実行されること。許可パスの絞り込みがなく、クラスタ・ノード・スナップショットの情報も読めること。

    【前提と手順】
    手順:
      1. 直接読んで、flush の累計回数を控える
      2. EP-15 に `GET /_flush`、`GET /_refresh`、`GET /loreley-jobs/_refresh`、
         `GET /loreley-jobs/_search?scroll=1m`(本文 `{"size": 1}`)を渡す
      3. 再び flush の累計回数を読む
      4. EP-15 に `GET /_nodes`、`GET /_cluster/settings`、`GET /_snapshot` を渡す

    【期待する結果とその根拠】
    - 手順 2: どれも `status=200`。`_flush`・`_refresh` は `_shards.failed=0`、scroll の検索は `_scroll_id` を
      返す(admin-api 7.2 の P1: 副作用のある GET は送れる。GET の `/_flush` は未確認だった(AAPI-U-14)が、
      実機で受け付けられる)。
    - 手順 3: flush の累計回数が、`/_flush` の応答の `_shards.successful` 以上に増えている(`GET /_flush` が
      実際に実行された副作用の観測。実測は `[observed]` に出す)。
    - 手順 4: どれも `status=200` で JSON として読め、`/_nodes` は `nodes` を、`/_cluster/settings` は
      `persistent` と `transient` を持つ(ユーザー回答 2026-12-03: 任意パスの GET・HEAD が、`api` 用の
      ユーザーに許された範囲で読める)。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch が、GET の `/_flush`・`/_refresh`・scroll を受け付けること(副作用のある GET を許すと
    決めた根拠の実機確認)。
    """
    flushes_before = opensearch.total_flushes()

    flush = relay(api, "GET", "/_flush")
    refresh_all = relay(api, "GET", "/_refresh")
    refresh_index = relay(api, "GET", f"/{JOBS_INDEX}/_refresh")
    scroll = relay(api, "GET", f"/{JOBS_INDEX}/_search?scroll=1m", '{"size": 1}')
    flushes_after = opensearch.total_flushes()

    for relayed in (flush, refresh_all, refresh_index):
        assert relayed["status"] == 200, f"the GET must be accepted: {relayed}"
        assert parse_json_body(relayed)["_shards"]["failed"] == 0, (
            f"no shard may fail: {relayed['body'][:300]}"
        )
    assert scroll["status"] == 200, f"a scroll search must be accepted: {scroll}"
    assert "_scroll_id" in parse_json_body(scroll), (
        f"the scroll context must be created: {scroll['body'][:300]}"
    )
    flush_shards = parse_json_body(flush)["_shards"]
    observed(
        "AIT-78 flush total before / after, /_flush _shards",
        {"before": flushes_before, "after": flushes_after, "shards": flush_shards},
    )
    assert flushes_after - flushes_before >= flush_shards["successful"], (
        f"GET /_flush must flush every successful shard "
        f"(total {flushes_before} -> {flushes_after}, _shards {flush_shards})"
    )

    nodes = relay(api, "GET", "/_nodes")
    cluster_settings = relay(api, "GET", "/_cluster/settings")
    snapshots = relay(api, "GET", "/_snapshot")
    for relayed in (nodes, cluster_settings, snapshots):
        assert relayed["status"] == 200, f"cluster information must be readable: {relayed}"
        assert isinstance(parse_json_body(relayed), dict)
    assert parse_json_body(nodes)["nodes"], f"_nodes must list the nodes: {nodes['body'][:300]}"
    assert {"persistent", "transient"} <= set(parse_json_body(cluster_settings)), (
        f"_cluster/settings must have persistent and transient: {cluster_settings['body'][:300]}"
    )


def test_japanese_text_round_trips_through_the_relay(api: AdminApi) -> None:
    """【何を確認するか】(AIT-79)
    日本語を含む本文を送り、応答の日本語が `body` に文字化けなく戻ること(UTF-8 の往復)。

    【前提と手順】
    手順: 副作用のない読み取りの `GET /_analyze` に、`standard` トークナイザと日本語の文字列
    (`日本語の検索`)を、`ensure_ascii=False`(エスケープせず、文字そのもの)の JSON で渡す。

    【期待する結果とその根拠】
    - `status=200`。`tokens[].token` を順に連結すると元の文字列と一致し、日本語の(ASCII でない)
      トークンを含む(分割の細かさは `standard` の仕様に任せ、連結で確かめる)。
    - 文字列は、EP-15 の要求(JSON)→ `body` → UTF-8 で送信 → OpenSearch → UTF-8 で読んで `body` の
      往復で、欠けたり置換されたりしない(admin-api 7.2: UTF-8 として読み、不正なバイトだけ置換する)。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch が、UTF-8 の本文を読み、UTF-8 の応答を返すこと。
    """
    text = "日本語の検索"
    analyze_body = json.dumps({"tokenizer": "standard", "text": text}, ensure_ascii=False)

    relayed = relay(api, "GET", "/_analyze", analyze_body)

    assert relayed["status"] == 200, f"_analyze must succeed: {relayed['body'][:300]}"
    tokens = [token["token"] for token in parse_json_body(relayed)["tokens"]]
    assert "".join(tokens) == text, f"the tokens must restore the text: {tokens}"
    assert any(not token.isascii() for token in tokens), f"the tokens must be Japanese: {tokens}"
