# 実装と検証(P1〜P4)

- 日付: 2026-12-17
- 比較基準: `01751914190d7b4477ff48d3a6d6cc3ffc6cbcd3`(ブランチ `feature/nginx-access-log-query`)

## 実施した作業

- P1・P2(`code-implementer`): アクセスログの形式を変え、確認テスト AIT-89 を足した。
- メインエージェント: 名指しに `size`(件数)と `state`(OpenSearch 画面のクラスタ状態。green・yellow・red の列挙値)を足した。Admin View の URL が使う名前で、`code-implementer` が一覧にないと指摘した。
- P3(`document-writer`): 設計書 2 本と README 2 本を追従した。HO-93 は「一部対応」(アクセスログは対応済み、エラーログは対象外)。

## 変更ファイル

- `apps/web/nginx/default.conf`
- `tests/integration/api/`: `test_89_web_logs.py`(新規)、`support.py`、`compose.test.yaml`(コメント)、`README.md`
- `scripts/run-api-integration-test.sh`
- `docs/v0.x/system-design/api/api-base-design-v0.9.md`、`docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.7.md`
- `deploy/compose/README.md`

## 判断

- 値は `$request_uri` から `map` で取り出す(`try_files` の内部リダイレクトで `$args` が消えるため)。区切りは `&` だけにする(値の中の `?` の後ろを別のパラメーターと誤認しない)。
- `source_ids`・`source` は、続いて並ぶ分だけを出す。
- `q`(Search View・Search API の検索語、OpenSearch 画面のインデックス名の絞り込み)と未知の名前は出さない。

## 検証

| 内容 | 結果 |
| --- | --- |
| `nginx -t`(本番と同じイメージ、api なし。`code-implementer`) | 成功 |
| `default.conf` を元に戻して AIT-89(`code-implementer`。検出力の確認) | 7 件すべて失敗(期待どおり) |
| `scripts/run-api-integration-test.sh -k "test_01 or test_89"`(`size`・`state` の追加後にメインが再実行) | 12 passed、156 deselected |
| `scripts/run-admin-real-backend-test.sh`(同上) | 8 passed |
| `tests/integration/api` の `ruff format`・`ruff check` | 成功 |

モック E2E は `apps/web/src` を変えていないので実行しない。結合テストの全件は PR の CI で確かめる。

## 未対応・次にやること

- エラーログには検索語が出る場合がある(ユーザー判断で対象外)。
- 次はレビュー(`code-reviewer`・`test-reviewer`・`document-reviewer`)。
