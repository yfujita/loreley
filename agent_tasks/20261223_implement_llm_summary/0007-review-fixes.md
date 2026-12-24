# P4 レビューと指摘への対応

## レビュー結果
- code-reviewer: Critical 0、Important 1(不正なプロキシ設定で起動時のトレースバックにパスワードの断片)、Suggestion 1(`UnicodeError` の漏れ)、Nitpick 1。
- test-reviewer: Important 1(timeout の配線が未検証)、Suggestion 3、Nitpick 2。
- document-reviewer(README): Important 3(再ビルド手順、送信対象を選べるように読める、プロキシは `.env` で渡らない)、Suggestion 4、Nitpick 1。

## 対応
- 全件を反映した(コード・テストは code-implementer、README は P3 の担当、arch 7.7 の追記とテスト見出しはメイン)。
- 追加した挙動: `LlmClientEnvironmentError` → 固定文の `StartupError`、`UnicodeError` → `PROVIDER_ERROR`、BASE_URL のホストラベル長の検査。
- code-reviewer の再レビュー: 「可」(残った Nitpick 2 件も反映)。README の修正の再レビューはしていない(P7 で確認する)。

## 検証(メインで実行、最終状態)
- `ruff check`、`ruff format --check`、`pytest` 2253 件成功。
- `scripts/run-indexer-integration-test.sh` 40 件成功。
- crawler・api・mcp の結合テストは P3 の時点で成功。以降 compose・スクリプトは変えていない。

## 次にやること
- P5(実 API 確認)。`deploy/compose/.env` がないため、ユーザーの設定待ち。
