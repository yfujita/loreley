# レビューと結合テスト

- code-reviewer: Critical・Important の指摘なし。任意の指摘 4 件(`*_LOG_LEVEL` がないサービス、`down` でもログが消える、ログの保存先の例、`compose.override.yaml` への統一)をすべて README に反映した
- `scripts/run-indexer-integration-test.sh`: 成功(終了コード 0)。ほかの結合テストは PR の CI で実行する
- 未対応: 設計書 7.7 の記述は更新していない(0002)
