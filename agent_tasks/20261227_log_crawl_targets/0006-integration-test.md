# フェーズ5: 結合テスト

## 結果
`scripts/run-crawler-integration-test.sh --keep`: 43 passed。確認後に down -v と data/ の削除で片付けた(コンテナ・ロックの残りなし)。

## 実ログ(crawler コンテナ)の確認
- 出た: Web の「要求を送る」164 行、FS の scanning a directory 13 行・reading a file 32 行、原本サイズ超過の WARN 4 行、Web の列挙に失敗した 9 行。いずれも job_id・source_id・stage 付き。
- Traceback・ERROR・FS の絶対パス(path=/, target=/)は 0。
- 実ログで確認できなかったもの(該当の事象がシナリオに無い。単体テストでは確認済み): クエリ付き URL の伏せ(クエリ付き URL の要求が 1 件も無い)、取得のスキップ WARN、FS の列挙失敗 WARN、ソースを開けない WARN。

## 次にやること
フェーズ6(task-reviewer)、フェーズ7(コミット・PR・ci-result)。
