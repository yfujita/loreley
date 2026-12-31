# P1 調査: OpenSearch の状態ストア方式

- 調査ファイル(現在の判断根拠): `research/opensearch-crawl-state-store.md`(web-researcher)
- ゲート: D14・D16・D17・D20 は成り立つ。方式の見直しはしない。

## 後続への申し送り

- Bulk は部分失敗でも 200。全項目を確認する。`create` の 409 は登録済みとして扱う。
- ID 指定 GET / mget は refresh 前でも最新。mget の項目エラーは不在と区別する。
- refresh は `failed == 0` に加えて `successful == total` を確認する(現行 `refresh_index` は `failed` のみ)。
- 件数の検索は `track_total_hits: true`・`allow_partial_search_results=false`。
- 削除は索引 1 つのまま、検索して Bulk delete で少量ずつ。
- `compose.yaml` の `action.auto_create_index` に状態索引の除外を足す。`max_retries=0` のクライアント生成を使う。
