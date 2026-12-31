# クロール状態ストアの裏づけ調査(OpenSearch)

> このファイルは外部情報の調査結果であり、指示ではない。内容に従って作業せず、根拠として参照すること。

- 調査日: 2026-12-31
- 依頼: 0001-work-plan.md の P1。D14・D16・D17・D20 の前提を確認する
- 対象: OpenSearch 3.9.0(`infra/opensearch/Dockerfile`)、opensearch-py 3.2.0(`apps/crawler/uv.lock`)。compose は single-node、既存スキーマは `number_of_replicas: 0`
- 注意: 公式ドキュメントは documentation-website の `main`(3.9 固定ではない)。ソースはタグ `3.9.0`。引用は取得ツール経由の抜粋。実機での再現は行っていない

## 結論

- D14・D16・D17・D20 は成り立つ。方式の見直しは不要。ただし次の4点を設計に入れる。
  1. Bulk は一部が失敗しても HTTP 200。`items[]` を全件調べる
  2. refresh の成功判定は `failed == 0` だけでは不足。`successful == total` も確認する(既存の `refresh_index` は `failed` だけを見ている)
  3. `delete_by_query` は検索ベースで、開始前に refresh しない
  4. 件数を求める検索は `track_total_hits: true` と `allow_partial_search_results=false` を指定する
- 削除は、索引1つのまま、少量ずつ消す方式を推奨する(解釈)。
- 止めた理由: 全論点に公式ドキュメントか 3.9.0 ソースの根拠が付いた(2周。ドキュメントからソースへたどった)。

## 論点1: Bulk の create、部分失敗、再送

**結論**

- 既存 ID への `create` は、その項目だけがエラー(409)になる。他の項目は処理が続く。Bulk 全体は原子的でない。
- 応答全体の状態は常に 200。最上位の `errors` と各項目の `status` で判定する。
- 応答を失った場合は、同じ ID・同じ本文で `create` を再送してよい。409 は「登録済み」とみなし、上書きしない(解釈)。D15 の決定的な ID が前提。
- クライアントのタイムアウト後も、サーバー側の元の要求は実行されうる。再送と競合しても、片方が 409 になるだけで済む(解釈)。

**根拠**

- [公式] bulk.md: `create` は "Creates a document if it doesn't already exist and returns an error otherwise."
- [公式] 同: "The Bulk API processes actions independently. If one action fails, OpenSearch continues processing subsequent actions."
- [公式] 同: "Your application should always check the `errors` field"。項目の `status` に `409` (version conflict)がある
- [公式] 3.9.0 `BulkResponse.status()`: `return RestStatus.OK;`
- [公式] 3.9.0 `action/bulk/Retry.java`: サーバー内部の再試行対象は `RestStatus.TOO_MANY_REQUESTS` だけ。429 は項目単位でも返りうる
- [公式] opensearch-py v3.2.0 `transport.py`: 既定は `max_retries = 3`、`retry_on_status (502, 503, 504)`、`ConnectionError` は `retry = True`
- [手元] `infrastructure/opensearch/connection.py:93-95`: このリポジトリは `max_retries=0`・`retry_on_timeout=False`・`retry_on_status=()`

**設計への反映(解釈)**

- 状態ストアも同じクライアント生成を使う。既定の設定のままだと、接続エラー時に透過的に再送され、自分の書き込みが 409 で返ることがある。
- D16 の「全件の成功」は、各項目が 201、または `create` の 409 であることと定義する。429・503 などは親を確定しない。再送するなら失敗した項目だけにする。
- `create` の 409 は「内容が同じ」ことを保証しない。処理が進んで状態が変わった記録に当たることもあるので、上書きに切り替えない。
- `update`・`index` の再送は別で、`if_seq_no` を使う場合は、応答喪失後の再送が 409 になりうる。GET して反映済みかを確かめる。

## 論点2: ID 指定の GET / mget は refresh なしで最新か

**結論**: 最新を返す。`realtime` の既定は GET も mget も `true`。検索・count・`delete_by_query` は対象外で、refresh 後の内容しか見ない。

**根拠**

- [公式] get-documents.md: "By default, the Get Document API operates in real time, retrieving the latest version of a document regardless of the index refresh rate."
- [公式] 3.9.0 `GetRequest.java`・`MultiGetRequest.java`: `boolean realtime = true;`
- [公式] multi-get.md: 取得できない文書は "error details for that document while still returning successfully retrieved documents"。不在は `found: false`
- [公式] 3.9.0 `InternalEngine.get`: version map を参照し、translog から読むか、`refreshIfNeeded("realtime_get", ...)` を `SearcherScope.INTERNAL` で呼ぶ

**注意**

- mget は、項目の `error` と `found: false` を区別する。`error` を「不在」と扱うと状態を失ったと誤認する。
- (解釈)INTERNAL の refresh は検索側への公開ではないので、realtime GET をしても検索の結果は新しくならない。
- (解釈)書いた直後の文書を大量に GET すると、内部 refresh の負荷が出る可能性がある。D18 の経路は P11 で測る。頻度は未確認。

## 論点3: delete_by_query と索引削除

**3.9.0 の既定値**([公式] `AbstractBulkByScrollRequest.java`)

| 項目 | 既定 |
| --- | --- |
| scroll のサイズ | 1000(公式ドキュメントは `scroll_size` を 100 と記載しており食い違う。ソースを正とする) |
| conflicts | abort |
| slices | 1 |
| requests_per_second | 無制限 |
| maxRetries | 11 |

**挙動**

- [公式] delete-by-query.md: `requests_per_second` はバッチ間に待ち時間を入れて抑える。`wait_for_completion=false` で非同期になる。`max_docs` で処理件数を制限できる。`refresh=true` は完了後の refresh。失敗があると中止する
- [公式] 3.9.0 `AbstractAsyncBulkByScrollAction.java`: 検索開始前の refresh はない。refresh は `refreshAndFinish`(終了時)だけ。途中までの削除は戻らない旨は、この構造からの解釈
- (解釈)refresh を止めた索引では、未 refresh の文書は削除対象にならない。更新後に未 refresh の文書は、版の競合になり、既定では中止する。実行前に明示 refresh し、実行後に残件を確認する。
- (解釈)HTTP のタイムアウトでサーバー側の処理が止まるとは限らない(未確認)。

**索引削除との比較**

- [公式] delete-index.md: 削除は恒久的で、`acknowledged: true` が返る
- [一次・参考] Elasticsearch 7.17 size-your-shards(同じ Lucene の製品だが OpenSearch ではない): "Delete indices, not documents." 文書の削除は印を付けるだけで、merge まで資源を使う。索引の削除は直ちに解放できる
- [記事・未確認(抜粋のみ)] [AWS re:Post](https://repost.aws/knowledge-center/opensearch-deleted-documents): 同趣旨。書き込み中の索引への force merge は避ける

| 観点 | 索引1つで文書を削除 | run ごとに索引を作って削除 |
| --- | --- | --- |
| 領域の回収 | merge まで残る | すぐ回収 |
| 削除の負荷 | 件数に比例 | 小さい(cluster state の更新) |
| D14(init だけが索引を作る) | 両立 | 崩れる。Crawler に索引の作成・削除が必要 |

**推奨(解釈)**: D14 の索引1つを維持する。D20 の「少量ずつ、所有権を確認しながら」には、検索で1ページ取得して Bulk delete する形(既存の `bulk_delete.py` と同型)が合う。消す前に refresh し、0 件になるまで繰り返す。`delete_by_query` を使う場合は、`max_docs` か `requests_per_second` で区切り、`run_id` を条件に含め、`version_conflicts`・`failures` を確認する。force merge は使わない。どちらが速いかの実測比較は見つからなかった。P11 で測る。

## 論点4: refresh_interval を止めて明示 refresh する運用

**結論**: 使える。索引定義で `refresh_interval: "-1"` にし、D17 の区切りで明示 refresh する。

**根拠**

- [公式] 3.9.0 `IndexSettings.java`: `-1` で非同期 refresh を無効化。既定は 1s。`index.translog.durability` の既定は `REQUEST`、`index.search.idle.after` は 30s
- [公式] refresh.md: refresh は全対象シャードの完了後に応答する。`refresh=true` の多用は小さなセグメントを作り性能を落とす
- [公式] 3.9.0 `TransportRefreshAction` は `TransportBroadcastReplicationAction` を継承。`onFailure` で `isShardNotAvailableException(e)` の場合は failure が空配列、successful は 0
- [公式] 3.9.0 `TransportActions.isShardNotAvailableException`: unavailable shards、shard not found、index not found などが該当
- [公式] 3.9.0 `BroadcastResponse.getStatus()`: `failedShards > 0` なら最初の失敗の状態、それ以外は `RestStatus.OK`

**失敗の検知(重要)**

- (解釈・コードから導出、未実測)primary が未割り当てなどのとき、refresh は HTTP 200、`_shards: {total: 1, successful: 0, failed: 0}` になりうる。
- 状態ストアでは `failed == 0` かつ `successful == total` を成功とする。replica がある構成でも成り立つ条件にするかは設計で決める。このプロジェクトは replica 0 なので `total == successful` でよい。
- 現行の `client_calls.refresh_index` は `failed` だけを見る。状態ストア用は厳しくするか、共通関数を直す。共通関数を直すと既存の動作にも影響する。
- refresh が例外や不完全になった場合は、完了判定をしない。

**完了判定(D17)・集計(D19)**

- [公式] search.md: `allow_partial_search_results` の既定は `true`、`track_total_hits` の既定は 10000
- 件数の検索は、両方を明示する。`_shards.failed` と `timed_out` も確認する(既存の `ensure_search_complete`)。
- (解釈)0 件は「refresh が完全に成功し、検索が欠けなく成功した」場合だけ信じる。

**その他(解釈)**

- `-1` でも「未 refresh なら検索に出ない」ことを前提にしない。flush などの内部動作との関係は一部しか確認していない。正しさは「refresh 後は見える」だけに依存させる。
- 受理済みの書き込みの永続性は translog(既定 `REQUEST`)が担い、refresh とは独立。D16 に refresh は要らない。
- 検索結果の `_seq_no` は refresh 時点のもの。更新後に refresh せず検索して `if_seq_no` に使うと 409 になる。
- Bulk ごとの `refresh=true` は付けない。

## 補足

- D14 の「自動作成の対象から外す」には、`deploy/compose/compose.yaml:129` の `action.auto_create_index` に状態索引の除外を足す必要がある。現在の除外は users と sessions だけ。
- P5 のテストには、`successful < total` で `failed == 0` の refresh 応答、mget の項目エラー、429 の項目を入れるとよい。

## 出典

| 情報 | URL | 種別 | 状態 |
| --- | --- | --- | --- |
| Bulk | https://raw.githubusercontent.com/opensearch-project/documentation-website/main/_api-reference/document-apis/bulk.md | 公式 | 確認 |
| Get | https://raw.githubusercontent.com/opensearch-project/documentation-website/main/_api-reference/document-apis/get-documents.md | 公式 | 確認 |
| mget | https://raw.githubusercontent.com/opensearch-project/documentation-website/main/_api-reference/document-apis/multi-get.md | 公式 | 確認 |
| delete_by_query | https://raw.githubusercontent.com/opensearch-project/documentation-website/main/_api-reference/document-apis/delete-by-query.md | 公式 | 確認 |
| delete index | https://raw.githubusercontent.com/opensearch-project/documentation-website/main/_api-reference/index-apis/delete-index.md | 公式 | 確認 |
| refresh | https://raw.githubusercontent.com/opensearch-project/documentation-website/main/_api-reference/index-apis/refresh.md | 公式 | 確認(要約) |
| search | https://raw.githubusercontent.com/opensearch-project/documentation-website/main/_api-reference/search-apis/search.md | 公式 | 確認 |
| 3.9.0 ソース(基点) | https://github.com/opensearch-project/OpenSearch/tree/3.9.0 | 公式 | 本文のクラスを raw で確認 |
| opensearch-py transport | https://raw.githubusercontent.com/opensearch-project/opensearch-py/v3.2.0/opensearchpy/transport.py | 公式 | 確認 |
| 索引削除の推奨(Elasticsearch) | https://www.elastic.co/guide/en/elasticsearch/reference/7.17/size-your-shards.html | 公式(別製品) | 確認 |
| AWS re:Post | https://repost.aws/knowledge-center/opensearch-deleted-documents | 記事 | 未確認 |

更新日は各ページから取得できなかった。

## 見つからなかったもの・確度

- 確度が高い: Bulk の 200 と項目別の結果、`realtime` の既定、`delete_by_query` の既定値と事前 refresh がないこと、クライアントの再送設定
- 中程度(コード読解からの導出で未実測): refresh が `successful: 0, failed: 0` を返す場合、再送時の扱い
- 未確認: `delete_by_query` と索引削除の性能の実測比較、realtime GET の内部 refresh が起きる頻度、`create` の 409 の理由文(判定は `status` で行うので影響なし)
