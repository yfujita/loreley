# P8 中間レビューと修正

- code-reviewer: Critical 0、Important 1(連続スキップの上限で失敗するとスキップが保存されず、再開が進まない)、Suggestion 2。
- test-reviewer: Critical 1(停止の総当たりが「再開した」ことを確認していない)、Important 6、Suggestion 7。
- 対応: すべて反映(S-1「総当たりを OpenSearch 実装でも回す」は、テストの状態参照がメモリ実装に依存し高コストのため見送り。両実装の契約テストで補う)。
- 検証: crawler pytest 6482 passed / 3 skipped、ruff 成功。指摘に対応する変異でテストが失敗することを確認。
- PR に記載: 上限で失敗した実行は再開のたびに約 20 件ずつ前進するため、一部だけ停止しているソースは再開を重ねると完了しうる(crawl-state 5.6)。
- 次: 同じレビュアーの再確認、P10。
