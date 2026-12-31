# `loreley-crawl-state` Schema 設計書 v0.1

- 版: v0.1(2026-12-31)
- 前版: なし(新規)
- 対象: Crawler が、クロールの途中の状態を保存する Store 層の索引。
- 出典: タスク `20261231_crawl_state_persistence`(GitHub Issue #179)。状態の意味・遷移・書き込み順の正本は `../../crawler/crawl-state-v0.1.md`(以下 crawl-state)。本書は、索引の設定・項目・ID の正本。
- 区分: 管理用の索引を設け、一般の検索対象に含めず、アクセスを必要なサービスに限ることは**確定**(0000)。索引を 1 つにすること、項目、ID は**採用した案**(ユーザーの包括指示による。個別の確認はない)。

---

## 1. 位置づけ

- 読み書きするのは **Crawler だけ**。Indexer・Admin API・Search API は使わない。
- 索引は `opensearch-init` だけが作る。Crawler は作らない。
- 消えても、検索結果とジョブ履歴には影響しない。中断したクロールを再開できなくなるだけ。

## 2. 索引の設定

| 設定 | 値 | 理由 |
| --- | --- | --- |
| 名前 | `loreley-crawl-state` | 変数は 5章 |
| シャード / レプリカ | 1 / 0 | ほかの索引と同じ |
| `refresh_interval` | `-1` | 必要なときだけ明示的に refresh する(crawl-state の 3.4)。受け付けた書き込みの永続性は translog が担い、refresh によらない(調査の論点 4) |
| `dynamic` | `strict` | 項目名の誤りを、書き込みの失敗として見つける |
| 自動作成 | 対象から外す | 索引がないまま書き込むと、誤ったマッピングで作られるため |

## 3. 項目

「索引」が「しない」の項目は、`keyword` で `index: false`・`doc_values: false`(`_source` にだけ残る。長さの制限を受けない)。日時はほかの索引と同じ UTC・ISO 8601・ミリ秒の文字列。値のない項目は保存しない。

### 3.1 共通

| 項目 | 型 | 索引 | 内容 |
| --- | --- | --- | --- |
| `record_type` | keyword | する | `run` / `target` / `document` |
| `source_id` | keyword | する | |
| `run_id` | keyword | する | |
| `status` | keyword | する | crawl-state の 2.2〜2.4 |
| `seq` | long | する | 登録順の連番(`target`・`document`)。1 つの実行の中で、対象と文書に共通の 1 つの列。再開したら、保存済みの最大値 + 1 から続ける |

### 3.2 `run`

| 項目 | 型 | 索引 | 内容 |
| --- | --- | --- | --- |
| `job_id` | keyword | する | 最後に進めたジョブ |
| `attempt` | integer | する | 試行の回数(1 から) |
| `unresumable_reason` | keyword | する | `status=unresumable` のときだけ |
| `format_version` | integer | する | 状態の形式の版 |
| `connector_type` | keyword | する | |
| `connector_config_digest` | keyword | しない | crawl-state の 5.2 |
| `force_delete`、`rewrite_mode` | boolean | する | |
| `max_raw_bytes` | long | する | |
| `expected_enumerated_count` | long | する | ジョブが数えた列挙数(crawl-state の 6.4) |
| `started_at`、`updated_at` | date | する | |

### 3.3 `target`

| 項目 | 型 | 索引 | 内容 |
| --- | --- | --- | --- |
| `key` | keyword | しない | 対象のキー。**ASCII の JSON 文字列**(下記) |
| `visited`、`counted` | boolean | する | |
| `failure` | keyword | しない | Connector だけが解釈する文字列 |
| `secret_url_excluded_count` | integer | する | 合計を求める |
| `is_retry` | boolean | する | `skipped` から戻して、まだ確定していないときだけ真(crawl-state の 5.6) |

### 3.4 `document`

| 項目 | 型 | 索引 | 内容 |
| --- | --- | --- | --- |
| `document_id` | keyword | する | `status=invalid` にはない |
| `external_id` | keyword | しない | 規則を適用する前の値。ASCII の JSON 文字列 |
| `locator` | keyword | しない | 同上。`status=invalid` にはない |
| `size_hint` | long | する | |
| `display_name` | keyword | しない | 表示形。`status=invalid` では、`external_id` の表示形 |
| `change` | keyword | する | `created` / `updated` / `unchanged`。`registered` だけ |
| `extract_failed` | boolean | する | `registered` だけ |
| `error_message` | keyword | しない | `invalid` だけ |
| `is_retry` | boolean | する | 3.3 と同じ |

**ASCII の JSON 文字列**: `json.dumps(value, ensure_ascii=True)` の結果。FS の名前は孤立サロゲートを含みうるので、そのままでは OpenSearch に送れない。`\udc80` の形にして送り、`json.loads` で同じ値に戻す。

## 4. 記録の ID

`H(a, b)` は、`a`・NUL・`b` を UTF-8(`surrogatepass`)でつないだものの SHA-256(16 進)。

| 記録 | ID |
| --- | --- |
| 実行 | `run-{source_id}` |
| 探索対象 | `target-` + `H(run_id, key)` |
| 文書 | `document-` + `H(run_id, document_id)` |
| 識別子エラーの文書 | `invalid-` + `H(run_id, external_id)`(規則を適用する前の値) |

- 同じ対象を 2 回登録しても、ID が同じなので 1 件になる。
- `run_id` を含むので、別の実行の記録とは重ならない。

## 5. `opensearch-init` と compose

`infra/opensearch/schema/crawl-state.json`(最後の最上位キーを `"mappings"` にする既存の形):

```json
{
  "settings": {
    "index": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "refresh_interval": "-1"
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "record_type":               { "type": "keyword" },
      "source_id":                 { "type": "keyword" },
      "run_id":                    { "type": "keyword" },
      "status":                    { "type": "keyword" },
      "seq":                       { "type": "long" },

      "job_id":                    { "type": "keyword" },
      "attempt":                   { "type": "integer" },
      "unresumable_reason":        { "type": "keyword" },
      "format_version":            { "type": "integer" },
      "connector_type":            { "type": "keyword" },
      "connector_config_digest":   { "type": "keyword", "index": false, "doc_values": false },
      "force_delete":              { "type": "boolean" },
      "rewrite_mode":              { "type": "boolean" },
      "max_raw_bytes":             { "type": "long" },
      "expected_enumerated_count": { "type": "long" },
      "started_at":                { "type": "date" },
      "updated_at":                { "type": "date" },

      "key":                       { "type": "keyword", "index": false, "doc_values": false },
      "visited":                   { "type": "boolean" },
      "counted":                   { "type": "boolean" },
      "is_retry":                  { "type": "boolean" },
      "failure":                   { "type": "keyword", "index": false, "doc_values": false },
      "secret_url_excluded_count": { "type": "integer" },

      "document_id":               { "type": "keyword" },
      "external_id":               { "type": "keyword", "index": false, "doc_values": false },
      "locator":                   { "type": "keyword", "index": false, "doc_values": false },
      "size_hint":                 { "type": "long" },
      "display_name":              { "type": "keyword", "index": false, "doc_values": false },
      "change":                    { "type": "keyword" },
      "extract_failed":            { "type": "boolean" },
      "error_message":             { "type": "keyword", "index": false, "doc_values": false }
    }
  }
}
```

| 場所 | 変更 |
| --- | --- |
| `infra/opensearch/init-indices.sh` | 変数 `CRAWL_STATE_INDEX_NAME`(既定 `loreley-crawl-state`)。`create_index_if_absent` と `extend_mapping` を呼ぶ |
| `deploy/compose/compose.yaml` | 変数 `LORELEY_CRAWL_STATE_INDEX_NAME` を、`opensearch`(`action.auto_create_index` の除外)、`opensearch-init`(`CRAWL_STATE_INDEX_NAME`)、`crawler`(`LORELEY_CRAWLER_CRAWL_STATE_INDEX_NAME`)に渡す。冒頭の「索引名の同値定義」の説明にも足す |
| `infra/opensearch/schema/jobs.json` | ジョブ記録の `resume` を `{ "type": "object", "enabled": false }` で足す(architecture v0.10 の 3.3.1) |

項目の型を変えるときは、索引を消して作り直してよい(途中の状態だけなので、移行しない)。同時に `STATE_FORMAT_VERSION` を上げる(ほかの上げる条件は crawl-state の 3.1)。
