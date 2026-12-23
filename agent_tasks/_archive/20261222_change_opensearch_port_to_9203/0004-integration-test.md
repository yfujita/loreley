# 0004 結合テスト(フェーズ 2)

別プロジェクトの fess-opensearch が 127.0.0.1:9200 を使用中の状態で、4 本を順番に実行した(コンテナは操作していない)。

| スクリプト | 結果 |
| --- | --- |
| run-indexer-integration-test.sh | 40 passed |
| run-crawler-integration-test.sh | 43 passed |
| run-api-integration-test.sh | 188 passed、19 skipped(test_85・test_86。環境変数で有効にする重いテスト) |
| run-admin-real-backend-test.sh | 10 passed |

実行後、Loreley のコンテナの残りはなく、9203 も解放されていた。

## 次にやること

コミット、PR、CI の確認。
